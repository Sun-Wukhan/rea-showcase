# REA Worked Example 2 — Release Exposure Audit

## Scenario (3 lines)
We "shipped" a small C game binary (`game-native`, built with `-g`, full symbols, and a planted marker string `SECRET_MARKER_DAMAGE_FORMULA`) the way a release page would serve it.
Using REA 6.10.1, we audited what a stranger who downloads that artifact can recover with static analysis alone — first from the binary as built, then from a `strip`ped copy of the same binary.
Result in one sentence: stripping removes the names and the source path, but the marker string, the compiler fingerprint, and the complete damage formula survive and decompile cleanly.

## Artifacts under test

| Artifact | File | Size | SHA-256 |
|---|---|---|---|
| Unstripped ("as built") | `release-unstripped/game-native` | 17,592 B | `2a195b6eb250ec8c5b886351b8e353bda6b66a3db82e393fb97743dad84b7729` |
| Stripped | `release-stripped/game-native` | 14,472 B | `b3693637209c947b9b60072fe8406e3cabd647799beb64c012d9ef8ee306e630` |
| Stripped + debug companion | `release-with-debug-companion/game-native` (+ `game-native.debug`) | 14,472 B (+ 6,224 B) | same binary as stripped |

Both binaries have the same BuildID (`5d7898e8b62248cb1c10ce747aaf0429293dd1c3`). The source is `native.c` from `~/workspace/rea-test/sample-game/` (the function is `calculate_damage`; `main` prints the marker string).

## Exact commands

Setup (REA env: Ghidra 12.2 + JDK 25 from `~/workspace/rea-test/rea-env.sh`):

```bash
source ~/workspace/rea-test/rea-env.sh
REA=~/workspace/rea-test/node_modules/.bin/rea
mkdir -p ~/workspace/rea-examples/release-audit/{release-unstripped,release-stripped,raw}

# the "shipped" artifacts
cp ~/workspace/rea-test/sample-game/game-native release-unstripped/game-native
strip -o release-stripped/game-native ~/workspace/rea-test/sample-game/game-native

# 1) the headline command — REA's release exposure audit, on both
$REA audit-release-exposure release-unstripped/game-native --format json
$REA audit-release-exposure release-stripped/game-native   --format json

# 1b) same audit, but with a .debug companion file accidentally shipped beside the binary
objcopy --only-keep-debug release-unstripped/game-native release-with-debug-companion/game-native.debug
cp release-stripped/game-native release-with-debug-companion/game-native
$REA audit-release-exposure release-with-debug-companion/game-native --format json

# 2) what the audit does NOT look at — the ELF's own symbols, strings, DWARF (see "Substitution note")
$REA inspect            <binary> --format json                                  # segment/procedure/string counts
$REA search             <binary> SECRET_MARKER --format json                    # marker string, literal search
$REA search             <binary> calculate_damage --kind procedures --format json
$REA search             <binary> ".*" --mode regex --format json                # full string inventory ("." used for stripped, see note)
$REA inspect-dwarf-units <binary> --format json                                 # source paths / producer from DWARF
$REA decompile          release-unstripped/game-native --procedure calculate_damage --format json
$REA decompile          release-stripped/game-native 0x101149 --format json     # same address — name no longer exists
```

Raw JSON for every run is in `raw/` (one file per command per binary, plus `.stderr.txt` files).

## What `audit-release-exposure` itself found

The audit runs 15 checks. On a bare ELF, most target other ecosystems (JS source maps, Electron fuses, Android manifests, Go/Rust metadata). For **both** binaries the result was identical:

- Summary: `exposed: 0, not_observed: 4, not_applicable: 6, unknown: 2, not_assessed: 3`, `no_exposure_observed_in_assessed_checks: true`
- `native.debug_companions`: **not_observed** — 0 companion files (`.pdb`/`.dSYM`/`.debug`/`.map`) beside either binary, because each binary sits alone in its folder.
- `native.hardening` and `macho.hardened_runtime`: **not_assessed** — the audit explicitly defers these to other tools.
- The audit never reads the ELF's symbol table, `.rodata` strings, or DWARF — so its "no exposure observed" verdict says nothing about the biggest leaks below. That gap is exactly why step 2 exists.

The one audit check that did fire, in the companion variant: ship a `.debug` file next to the (stripped) binary and `native.debug_companions` flips to **`exposed`, severity `medium`**, naming the file — i.e. the audit catches the classic "we stripped the binary but uploaded the debug symbols next to it" mistake. Remediation it prints: *"Do not ship .pdb, .dSYM, .debug, or linker map files beside the release."*

## Side-by-side: what static analysis actually recovers

| What a stranger recovers | Unstripped | Stripped |
|---|---|---|
| File size | 17,592 B | 14,472 B (−18%) |
| Segments (REA `inspect`) | 39 | 31 (`.symtab`/`.debug_*` etc. gone) |
| Procedures found (REA `inspect`) | 23 | 23 — **code is untouched by strip** |
| Strings found (REA `inspect` / `search`) | 81 | 40 |
| Function name `calculate_damage` | ✅ recovered as a named procedure at `0x101149` (REA `search --kind procedures`) | ❌ name gone — same search returns `[]` |
| Function `main` by name | ✅ (in string/symbol inventory) | ❌ |
| Marker string `SECRET_MARKER_DAMAGE_FORMULA` | ✅ at `0x102008`, 29 bytes, US-ASCII | ✅ **still there**, same address `0x102008` |
| Format string `"%d %s\n"` | ✅ | ✅ survives |
| Compiler fingerprint `GCC: (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0` (`.comment`) | ✅ | ✅ survives |
| Source file path (DWARF compile unit) | ✅ **absolute path**: `/home/hatch/workspace/rea-test/sample-game/native.c`, comp_dir `/home/hatch` | ❌ DWARF absent — `inspect-dwarf-units` reports `debug_info: "absent"`, 0 units |
| Full build flags (DWARF producer) | ✅ `GNU C17 13.3.0 -mtune=generic -march=x86-64 -g -O0 -fasynchronous-unwind-tables -fstack-protector-strong -fstack-clash-protection -fcf-protection` | ❌ gone with DWARF |
| Debug companion files beside the binary | none detected (0) | none detected (0); adding one → audit flags `exposed`/medium |
| Damage formula via decompile | ✅ named, with parameter names `base, distance, is_crit` and locals `dmg`, `falloff` | ✅ **identical logic** as `FUN_00101149(param_1, param_2, param_3)` — falloff `1.0 / 0.85 / 0.6` at distance `< 0x15 / < 0x33`, crit `× 1.75`, `return (int)(x + 0.5)` |
| Dynamic symbols (`printf`, `__libc_start_main`, `libc.so.6`, `GLIBC_2.2.5/2.34`) | ✅ | ✅ survive (the loader needs them) |

Strings removed by `strip` (41 of 81): the source path, the DWARF producer string, section names `.symtab`/`.strtab`/`.debug_*`, and internal symbol names (`calculate_damage`, `main`, `frame_dummy`, `deregister_tm_clones`, `crtstuff.c`, `Scrt1.o`, …).
Strings that survive `strip` (40 of 81): everything in `.rodata` and the dynamic sections — the marker, the format string, the GCC `.comment`, library names and version requirements, and the remaining section names.

## The story in interview terms

- **Unstripped release = source-code leak lite.** From the download alone, REA recovered the function name, the *absolute build-machine path* to the source file, the exact compiler version and every build flag, and a decompilation that is line-for-line the original algorithm. A competitor needs minutes, not days.
- **Stripping is hygiene, not protection.** It deletes the symbol table and DWARF (names, source paths, build flags) and shrinks the file 18% — worth doing, and it does force an analyst to work from addresses (`FUN_00101149`) instead of names.
- **But strings are data, not symbols.** `strip` never touches `.rodata`, so the marker string, format strings, and the compiler fingerprint ship verbatim in the "protected" binary. Anything sensitive embedded as a string literal — endpoints, keys, feature flags, debug markers — survives stripping. Verify with the evidence: the marker sits at `0x102008` in both files.
- **And the logic itself is unprotectable by stripping:** the stripped function decompiles to the identical formula. Stripping raises the cost of *reading* a binary; it does not change what the binary *reveals*.
- **The audit's real value is the packaging checks** — above all the debug-companion check, which caught the planted `.debug` file at medium severity. Its blind spot is the binary's own contents, which is why a release audit should pair it with symbol/string/DWARF inspection.

## Evidence IDs (REA evidence records, raw JSON in `raw/`)

| Run | Unstripped | Stripped |
|---|---|---|
| `audit-release-exposure` | `ev_a3a0b071f52c7fe6ea12619794a7caa76dea30f82c65593f4d36570264f54e35` | `ev_1742c15d2cc1c50e77a9aff217c54ddde3e2e1a33656fbb8c9041d4e600b929e` |
| `audit-release-exposure` (+ `.debug` companion) | — | `ev_01c6d05701f6fcb275b4bd402777dd5eeca2e2aca68eb06c8e4b71ce8a20f09e` |
| `inspect` | `ev_d401e0006b2349e1dfe7029c94668a9e769fe3d030026c6c4f180fc647b6c2d3` | `ev_250836601776e4eb8202f74bb5e769b9e0290c0bd68288f12d1c7206b0604336` |
| `search` marker string | `ev_199f37d91fcc38bb96fdd8e0c42c64e85584344f6b262f0926c9fc6eb2e06fc9` | `ev_f1675ab22bf4a501198513627eff7ec64885638cea9eb6ce29550c96ee5aa589` |
| `search` procedure `calculate_damage` | `ev_84c3d2007eed7b40af855f53fcd4e8e40402768a5816167c10d25bbc8468ea31` | `ev_5e70693ad8f05063b14c45ecb03857ae3e68815db2b6773409393e852f140433` (empty result — name absent) |
| `search` full string inventory | `ev_7c007782273ac245459d47bd941edc5c66917dc6aed3e791bb0369c47a4d0054` | `ev_6d5317f0e8e9ca78b6e7129534b78570464c4d199819a6ce8d23ef874a605084` |
| `inspect-dwarf-units` | `ev_a27881e2473371359eda7fb8d34bf3035c8643f66e3ff611860a075019f96855` | `ev_971143b929d1d9bb039909d87384d0771ef304764b363fd90fc5c02855783564` |
| `decompile` damage function | `ev_fdb34dcaa7a62c916dd3ee8c6f0142ea5dc13c2ef154c18d4ddb1c08957b263a` | `ev_6ab70a4a68d1a227c71aca45ecc59e5f5bd4369f187ea20cec86dccb72286daa` |

## Substitution note (performed openly, not silently)

`audit-release-exposure` ran successfully on both binaries (exit 0) — but for a bare native ELF its 15 checks are packaging-level (source maps, Electron fuses, debug companions, Go/Rust metadata, credential markers in *text members*) and none of them enumerate the ELF's own symbols, strings, or DWARF. Standing alone it would have reported "no exposure observed" for a binary that leaks its source path and a planted marker. The symbol/string/DWARF/decompile rows above therefore come from REA's `inspect`, `search`, `inspect-dwarf-units`, and `decompile` commands (Ghidra provider), run on the same two files; the audit's own findings (including the debug-companion catch) are reported separately above.

## Honest limitations

- **Toy target.** A 17 KB, `-O0`, two-function C binary is the easiest possible case: no optimisation, no obfuscation, no packing, no static linking. A real release (optimised, larger, maybe packed) recovers less cleanly — though the string/DWARF points generalise.
- **The audit's "no exposure" summary is scoped, not general.** REA itself states in the output: *"This report states what static analysis of the selected artifact recovered. It does not establish that the application is secure"* and *"Inventory covers root bytes only."* Three of its checks were `not_assessed` (hardening, Mach-O runtime, Android manifest) and two `unknown` (Go paths, Rust metadata — REA could not confirm absence).
- **One transient failure, recorded:** the first full-string search on the stripped binary (`search ".*" --mode regex`) failed with an unclassified Ghidra `execution_failure`; the retry overwrote its output file, so the incident is documented in `raw/TRANSIENT-FAILURE-note.md`. The identical inventory succeeded on re-run with pattern `"."` (same match set for non-empty strings), evidence `ev_6d5317f0…` above. All other commands succeeded first try.
- **`inspect` string counts (81/40) are Ghidra's inventory**, and the full `search` inventories returned exactly 81 and 40 values, so the two agree here; on other binaries the counts can differ by how each pass defines a string.
- DWARF reading via `inspect-dwarf-units` covers compile-unit headers only (REA notes child DIEs, types and line tables are not read) — enough for the source path and producer string, not a full line-level reconstruction.
- Nothing here was executed: all findings are static. The decompiled formula matches the known source (`native.c`) because we have ground truth to check against; on a real target that check is unavailable.
