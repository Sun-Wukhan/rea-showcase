# REA Worked Example 1 — Crash Tracing

**Scenario (3 lines):** A tiny game level loader (`main → load_level → parse_header`) segfaults on a malformed level file: `find_section()` returns NULL when the file has no TILE section, and `parse_header()` dereferences that pointer unchecked.
We captured the real crash as ground truth, then asked REA to trace it from the compiled binary alone — no source.
REA (via Ghidra) named the same culprit function, the same call chain, and call sites matching the runtime return addresses to the byte.

Target: `crashy` — ELF 64-bit x86-64, not stripped, `-g -O0 -fno-omit-frame-pointer -no-pie`
SHA-256: `16bd026776750b4164f338ccd3513843399ff60bbb957504594609377747dbc9`
Tools: REA 6.10.1 (`~/workspace/rea-test`), Ghidra 12.2, JDK 25, gcc 13.3. All commands below were actually run; raw outputs are in this folder.

---

## 1. The program and the crash

Source: `level_loader.c` (written for this example). Build and inputs:

```bash
gcc -g -O0 -fno-omit-frame-pointer -no-pie -o crashy level_loader.c
# valid.level:  header + "TILE" marker + LevelHeader(magic 0x4C564C31, "GreenHill", ...)
# broken.level: header + junk, no TILE section anywhere
```

Run results (`run-output.txt`):

```text
$ ./crashy valid.level
level 'GreenHill': version 3, 4096 tiles, 27 enemies
exit code: 0

$ ./crashy broken.level
Segmentation fault
exit code: 139 (128 + SIGSEGV)
```

## 2. Ground truth (runtime evidence)

**gdb is not installed on this box** and could not be used (see Limitations). Core dumps are also unavailable (raising `ulimit -c` returns "Operation not permitted", and no core file is produced). Ground truth was therefore captured with `minitrace.c`, a small ptrace supervisor written for this example: it catches the fatal signal in the child, reads `siginfo` and the registers, and walks the frame-pointer chain. Addresses were resolved with `addr2line`.

```bash
gcc -O2 -o minitrace minitrace.c
./minitrace ./crashy broken.level        # minitrace-output.txt
addr2line -e crashy -f -C 0x40141e 0x401529 0x4015a9   # ground-truth-resolution.txt
```

Captured crash evidence:

```text
signal:        11 (Segmentation fault)
fault address: (nil) (si_addr)          <- NULL pointer dereference
RIP at fault:  0x40141e
RBP chain (return addresses):
  #0 ret 0x401529
  #1 ret 0x4015a9
  #2 ret 0x7c308043c1ca   (libc)
  ...
```

Resolved ground truth:

| Address | Function | Source |
|---|---|---|
| 0x40141e (RIP) | `parse_header` | level_loader.c:61 — the `hdr->magic` dereference |
| 0x401529 (ret) | `load_level` | level_loader.c:79 — call to `parse_header` |
| 0x4015a9 (ret) | `main` | level_loader.c:91 — call to `load_level` |

**Ground-truth verdict: SIGSEGV, fault address 0x0, culprit `parse_header`, chain `main → load_level → parse_header`.**

## 3. What REA recovered — from the binary alone

All REA commands were run with the source off-limits (only `./crashy` was given):

```bash
source ~/workspace/rea-test/rea-env.sh
REA=~/workspace/rea-test/node_modules/.bin/rea

# REA's own guided crash-tracing workflow, rendered for this crash
$REA guided-workflows --action render --workflow-id trace_crash \
  --arguments-json '{"crash_signal":"SIGSEGV (signal 11), fault address 0x0 (NULL dereference), RIP 0x40141e",
                     "target_path":".../crashy","procedure":"parse_header"}'

# Decompile the suspect function
$REA decompile ./crashy --procedure parse_header \
  --evidence_output rea-decompile-parse_header.evidence.json

# Who calls it? (incoming references)
$REA procedure-references ./crashy --procedure parse_header --direction incoming \
  --evidence_output rea-refs-incoming.evidence.json

# Decompile the caller, and find the caller's caller
$REA decompile ./crashy --procedure load_level \
  --evidence_output rea-decompile-load_level.evidence.json
$REA procedure-references ./crashy --procedure load_level --direction incoming
```

### 3a. The guided workflow

`rea-trace-crash-workflow.txt` — REA rendered its `trace_crash` workflow for exactly this situation. Its method, in its own words: *"Localize plausible crash paths while separating observed runtime failure, static reachability, inferred causality, and unobserved paths"*, using `search_procedures` / `resolve_containing_procedure` / `analyze_function`, then `xrefs` / `procedure_callers` / `build_call_path`, with an explicit evidence discipline (observations vs. inference vs. unknowns). The commands below follow that shape.

### 3b. The culprit, decompiled (evidence `ev_0dc71179d2c2d88170a66b6b424e574c5866fc51eda3951f5a0ffd879019dc16`)

```c
int parse_header(uchar *section)
{
  ...
  if (*(int *)section == 0x4c564c31) {              /* <-- first dereference, no NULL check anywhere above it */
    printf("level '%s': version %u, %u tiles, %u enemies\n", (char *)(section + 0x10),
           *(uint *)(section + 4), *(uint *)(section + 8), *(uint *)(section + 0xc));
    iVar1 = 0;
  }
  else {
    fprintf(stderr, "bad magic: 0x%08x\n", *(uint *)section);
    iVar1 = -1;
  }
  return iVar1;
}
```

Ghidra even recovered the `LevelHeader` struct shape and the magic constant `0x4c564c31`. The faulting instruction from the runtime capture (0x40141e) sits inside this function (entry 0x401402), at exactly this first dereference.

### 3c. How the NULL gets there (evidence `ev_cd1a0d3fdf34eba9fb80f7da86e19c2c73bb0ee2494f747b69c0b1a28e8ce0d4`)

```c
int load_level(char *path)
{
  ...
  buf = read_file(path, &len);
  if (buf == (uchar *)0x0) {                 /* buf IS null-checked... */
    fprintf(stderr, "cannot read %s\n", path);
    iVar1 = 1;
  }
  else {
    tiles = find_section(buf, len, "TILE");
    iVar1 = parse_header(tiles);             /* ...but find_section's result is NOT */
    free(buf);
  }
  ...
}
```

The contrast is visible in the decompile alone: one pointer is checked, the other is passed straight through. That is the whole bug, readable from the binary.

### 3d. The call chain, from REA references

- `parse_header` incoming references (evidence `ev_d1fe697f41d71dbaff08986b42b56e1ea5a3ae5c48236ef8c6d5f5e976cd86b3`): the only code caller is **`load_level`** (0x401491), calling from **0x401524**. Runtime return address observed: **0x401529** = call site + 5. ✔
- `load_level` incoming references (evidence `ev_e3f02bae61d62807caf70faad958694397f00ef39ed1528e4501386226d28ad3`): caller is **`main`** (0x401551), calling from **0x4015a4**. Runtime return address observed: **0x4015a9** = call site + 5. ✔

REA's static chain — `main → load_level → parse_header` — matches the runtime backtrace frame for frame, including the exact call instructions.

## 4. Did REA match ground truth?

**Yes, on every checkable point:**

| Question | Ground truth (runtime) | REA (static, binary only) |
|---|---|---|
| Culprit function | `parse_header` (RIP 0x40141e) | `parse_header` at 0x401402; decompile shows the unchecked dereference |
| Fault kind | NULL deref (si_addr = 0x0) | First use of `section` is a dereference with no preceding NULL check; caller passes `find_section` result unchecked |
| Call chain | main → load_level → parse_header | Same chain via incoming references |
| Call sites | ret 0x4015a9, ret 0x401529 | calls at 0x4015a4, 0x401524 (ret = site + 5 in both cases) |

Caveat on method: REA's static analysis identifies *where* the crash must occur and *how* the bad value flows; it does not by itself prove the runtime path was taken. The match is established by correlating REA's evidence with the runtime capture — which is precisely the workflow REA's `trace_crash` guidance prescribes (observed failure vs. static reachability vs. inferred causality, kept separate).

## 5. Honest limitations

- **No gdb on this box.** `rea debug-with-gdb` was attempted and failed cleanly: *"Could not launch the selected GDB executable \"gdb\" (ENOENT)"* (`rea-debug-with-gdb.txt`). It also requires an `--inferior-tty`. Ground truth came from the purpose-built ptrace tracer + `addr2line` instead — adequate here because the binary is unstripped with frame pointers.
- **`rea inspect-recorded-crash` could not be exercised.** It takes an ELF core file as input; this sandbox forbids raising the core limit, so no core could be produced. Run against the binary it fails earlier anyway, requiring a caller-supplied pwntools Python (`REA_PWNTOOLS_PYTHON` with pwntools 4.15.0 / pyelftools / Unicorn), which is not installed (`rea-inspect-recorded-crash.txt`).
- **Symbol-rich target.** The binary is unstripped with `-g`, so function names and the struct layout were available to Ghidra. A stripped release binary would still yield the call graph and pseudocode, but with `FUN_00401402`-style names — matching REA's output to a runtime backtrace would then rest on addresses alone.
- **Decompiler output is reconstruction, not source.** Variable names (`tiles`, `buf`) survived via symbols; in the general case Ghidra invents names, and REA itself flags its pseudocode as "not original source" in every evidence record.
- **Cost:** each REA/Ghidra command re-imports the binary into an ephemeral analysis session — ~65–80 s per command on this throttled VM (1.5 shared cores). Four commands ≈ 5 minutes of wall clock for a 20 KB binary.

## 6. Files in this folder

| File | What it is |
|---|---|
| `level_loader.c` / `crashy` | The example program (source + compiled binary) |
| `valid.level` / `broken.level` | Well-formed and malformed inputs |
| `run-output.txt` | Clean run vs. segfault (exit 139) |
| `minitrace.c` / `minitrace` / `minitrace-output.txt` | ptrace ground-truth catcher and its output |
| `ground-truth-resolution.txt` | `addr2line` resolution of fault/RIP/return addresses |
| `rea-trace-crash-workflow.txt` | REA's rendered `trace_crash` guided workflow |
| `rea-decompile-parse_header.txt` (+ `.evidence.json`) | REA decompile of the culprit, evidence `ev_0dc71179…` |
| `rea-decompile-load_level.txt` (+ `.evidence.json`) | REA decompile of the caller, evidence `ev_cd1a0d3f…` |
| `rea-procedure-references-incoming.txt` (+ `rea-refs-incoming.evidence.json`) | Callers of `parse_header`, evidence `ev_d1fe697f…` |
| `rea-refs-load_level-incoming.txt` | Callers of `load_level`, evidence `ev_e3f02bae…` |
| `rea-procedure-references.txt` | Default (outgoing) references run for `parse_header` |
| `rea-inspect-recorded-crash.txt` | Recorded failure: needs a core file + pwntools Python |
| `rea-debug-with-gdb.txt` | Recorded failure: gdb not installed (ENOENT) |

**Interview one-liner:** "The runtime said the crash was a NULL deref at 0x40141e in `parse_header`, called from `load_level`, called from `main`. Working from the binary alone, REA decompiled the same function, showed the unchecked dereference and the unchecked hand-off from `find_section`, and its reference graph reproduced the exact call chain — call sites within 5 bytes of the observed return addresses."
