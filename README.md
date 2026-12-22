# Reverse Engineering Showcase

Everything I have reverse engineered with [REA (Reverse Engineer Anything)](https://github.com/morluto/rea)
(`rea-agents` 6.10.1, Ghidra 12.2) and hand-rolled parsers, each run against a real artifact and
verified against independent ground truth. Every claim in the reports traces to a raw tool output
kept in the same folder — REA returns Evidence records that separate what was *observed* in the
artifact from what was *inferred*, and these reports keep that discipline.

## Contents

- **Worked examples** (below) — three end-to-end REA workflows: crash tracing, a release
  exposure audit, and building an agent environment from a captured API.
- **[Nova the Squirrel](nova/REPORT.md)** — a legal homebrew NES game (GPL-3.0, MMC1)
  disassembled with Ghidra's 6502 pipeline: boot vectors, the textbook NES reset
  sequence, and the MMC1 bank switch inside NMI. The ROM itself is not committed.
- **[Nightly runs](nightly/)** — one new target reverse engineered every night
  (log: [TARGETS-LOG.md](nightly/TARGETS-LOG.md)):
  - [K67 release binary audit](nightly/2026-12-05-k67-release-binary/REPORT.md) — my own
    shipped Go binary: unstripped, 8,844 symbols, `(devel)` version stamp. Findings were
    fixed the next day (stripped, `-X main.version` stamped builds).
  - [Freedoom WAD teardown](nightly/2026-12-06-freedoom-wad/REPORT.md) — a hand-written
    parser validates both IWADs: 6,773 lumps, 68 maps, BSP/REJECT/BLOCKMAP structures
    exact, zero out-of-bounds lumps — and zero integrity protection by design.
  - [OpenWrt 24.10.2 firmware](nightly/2026-12-07-openwrt-firmware/REPORT.md) — boot chain
    verified byte-for-byte, a literal `# fake certificate` trailer after the gzip stream,
    and a default config posture held in check only by the WAN firewall rule.
  - [F-Droid client APK](nightly/2026-12-08-fdroid-apk/REPORT.md) — the store's whole trust
    model is single-signer TOFU: one pinned certificate, a signing cert from 2010, and a
    split network policy (cleartext for local/onion repos, HTTPS + Certificate
    Transparency for the public ones). The 100 MB JADX tree and the APK are not
    committed; the report and evidence summary carry the findings.
  - [WebTorrent Desktop 0.24.0](nightly/2026-12-09-webtorrent-desktop/REPORT.md) — an
    Electron bundle feature investigation: the torrent engine is a hidden 150×150
    window talking to the UI over IPC, both windows run `nodeIntegration: true` on
    Electron 10.1.0 (frozen since 2020), the playback server is reachable
    unauthenticated on the LAN, and the 36 MB ASAR ships 9,313 files of which 64 are
    the app itself. The ASAR and release zip are not committed; the header, full file
    listing and report carry the findings.
  - [fzf 0.65.1](nightly/2026-12-10-fzf-native-cli/REPORT.md) — the fuzzy finder's
    scoring engine recovered from its stripped release binary via the Go pclntab:
    FuzzyMatchV2's constants (bonus ×2 +16, gap penalties −3/−1, a 7×7 boundary
    bonus table), the slab allocator's fallback to V1, and scheme-dependent ranking
    confirmed black-box against the decompile. The binary and tarball are not
    committed; the function map, decompile and parser script carry the findings.
  - [jq 1.8.1 vs 1.8.2 version diff](nightly/2026-12-11-jq-version-diff/REPORT.md) —
    differential probing of two adjacent releases: 1.8.1 segfaults on 200k-deep
    filter nesting, aborts on a `_strindices` type confusion, and silently
    truncates `tonumber` on embedded NULs; 1.8.2 fixes all three (16 CVEs in a
    +12 KB delta, identical hardening profile). The binaries are not committed;
    the probe outputs and REA audits carry the findings.
  - [Lan Master v1.09 (NES homebrew)](nightly/2026-12-12-lan-master-nes/REPORT.md) —
    Shiru's public-domain puzzle game about wiring LANs: the NMI vector points
    into zero-page RAM and is armed by a safely ordered trampoline installer, all
    50 level passcodes sit in a packed-BCD table (level 50's code is 6502), and
    the win check is a flood-fill over nibble-packed connection masks. The ROM is
    not committed; the listing and table dumps carry the findings.
  - [SQLite 3.45.1](nightly/2026-12-13-sqlite3-native/REPORT.md) — the whole file
    format pivots on one 512-byte function, `sqlite3GetVarint`, decompiled as an
    unrolled 7-bit-per-byte ladder; WAL mode verified byte-for-byte in the header
    (bytes 18/19 = 2/2); and the hardened library still exports 1,422 symbols and
    self-reports 58 compile options, including SECURE_DELETE and loadable
    extensions. The binaries and test database are not committed; the REA
    evidence and format dumps carry the findings.
  - [Termux v0.118.3 APK](nightly/2026-12-14-termux-apk/REPORT.md) — a full Linux
    distro smuggled as a 29.4 MB ZIP inside a library's `.rodata` (3,490 files,
    1,146 symlinks), the GitHub build signed with a shared test key and
    `debuggable=true`, and the whole terminal reduced to a 9 KB JNI library with
    five exports. The APK and native libraries are not committed; the inventory,
    manifest and REA hardening files carry the findings.
  - [OVMF / EDK II 2025.02 UEFI firmware](nightly/2026-12-15-ovmf-uefi/REPORT.md) —
    the Debian package ships the snakeoil Secure Boot private key on purpose and
    the enrolled PK matches it byte for byte; the secboot variant is a different
    firmware, not a flag (an 18-module SMM stack replaces the shell and emulated
    variables); and the Microsoft VARS template's full PK/KEK/db chain parses
    clean. The firmware binaries and extracted certs are not committed; the
    parsers and parse outputs carry the findings.
  - [Joplin Desktop 3.7.24](nightly/2026-12-16-joplin-electron/REPORT.md) — an
    Electron bundle that ships its full TypeScript source, 1,696 source maps and
    its tests inside app.asar (extraction verified against the ASAR header
    hash); Electron fuses at factory defaults (RunAsNode on, ASAR integrity off)
    on a current Electron 42; and a genuinely well-built E2EE design underneath:
    11 methods, versioned JED headers, chunked PBKDF2-AES-GCM. The deb, the
    extracted trees and the 87 MB JS evidence file are not committed; the REA
    JSONs and report carry the findings.
  - [LibreQuake v0.09-beta PAK/BSP](nightly/2026-12-18-librequake-pak-bsp/REPORT.md) —
    one map in 54 (lq_e2m4) is secretly the extended BSP2 format, which a v29
    parser misreads as 17,727 corrupt visibility offsets; eleven episode maps
    are 11-to-15-entity placeholders while thirteen equally tiny maps are
    legitimate pickup brush models; and every worldspawn still carries the
    mapper's relative texture path. The 115 MB release zip is not committed;
    the parsers and their outputs carry the findings.
  - [age v1.2.1 encryption CLI](nightly/2026-12-19-age-encryption/REPORT.md) —
    the whole format is a 16-byte file key wrapped once per recipient under an
    HMAC'd text header; the STREAM payload's 64 KiB chunking and nonce layout
    were measured from output lengths alone and confirmed with one-bit tamper
    tests; and the official binary ships unstripped with full DWARF yet audits
    clean, because trimpath and a reproducible VCS stamp do the real work. The
    release tarball and ciphertext samples are not committed; the REA evidence
    JSONs and behaviour log carry the findings.
  - [direnv v2.38.2](nightly/2026-12-20-direnv-native/REPORT.md) — the stripped
    release binary gives up all 9,895 function names through its retained
    .gopclntab; the whole allow/trust model is two hash functions and a
    64-hex marker file; and a blocked .envrc still emits its watch state so
    the shell can track a file it refused to run. The binary itself is not
    committed; the REA JSONs, function map and behaviour transcript carry the
    findings.
  - [Terraformer v1.0.5 release audit](nightly/2026-12-21-terraformer-release/REPORT.md) —
    Navid's own shipped binary, audited with the same pipeline: the release was
    built from a dirty tree (vcs.modified=true, +dirty stamp), ships unstripped
    with DWARF leaking /home/runner CI paths that REA's own audit missed, and
    totals 268 assets and 22.92 GB with no checksums file. The report carries a
    five-point fix list for v1.0.6. The two sampled binaries are not committed;
    the REA JSONs and function lists carry the findings.
  - [Tobu Tobu Girl Deluxe](nightly/2026-12-22-tobu-tobu-girl-dx/REPORT.md) —
    a free open-source Game Boy platformer whose header and global checksums
    recompute exactly and whose SHA-256 matches two independent redistributors;
    the entire save system is 128 bytes of SRAM guarded by the ASCII magic
    "TOBUTOBU", all five interrupt vectors are trampolines into WRAM handler
    slots, and the last four banks are the MML-compiled soundtrack. The ROM
    itself is not committed; the analysis and checksums carry the findings.

## The worked examples

## The examples

### 1. [Crash tracing](crash-trace/REPORT.md)
A level loader (`main → load_level → parse_header`) segfaults on malformed input:
signal 11, NULL dereference. Ground truth was captured with a ptrace supervisor and
addr2line; REA, given only the binary, recovered the unchecked dereference from
decompilation and a static call chain matching the runtime chain exactly — its call
sites sit 5 bytes before the captured return addresses (0x4015a4/0x401524 vs
0x4015a9/0x401529), where the call instructions live.

### 2. [Release exposure audit](release-audit/REPORT.md)
`audit-release-exposure` on a shipped binary, unstripped vs stripped vs stripped with a
`.debug` companion beside it. The audit catches the classic mistake — ship the debug
companion and `native.debug_companions` flips to exposed/medium. Below the audit:
stripping removed names and DWARF (strings 81 → 40), but the marker string survived at
the **same address 0x102008 in both binaries**, and the stripped decompile still yields
the complete logic. Only the labels were gone.

### 3. [Agent / RL environment building](agent-env/REPORT.md)
A tiny notes API captured into a real HAR (7 exchanges) becomes a served agent
environment: `environment-build` projected 4 tools, served the 2 reads (one answered
from derived state, one by replaying the recording — provenance tags included), and
**withheld both writes** (`no-observation`, `no-state-target`) because the capture never
proved their effects. Fail-closed by design; three attempts to satisfy the write gate
are documented, including the one that followed REA's own hint.

## Also here

- [TALK-TRACK.md](TALK-TRACK.md) — how each example is presented: the 60-second story,
  the numbers worth quoting, and the hard follow-up questions with honest answers.

## Reproducing

The C and Python sources for every target are included (`crash-trace/*.c`,
`agent-env/*.py`, build commands in the reports). Compiled binaries are not committed;
rebuild them from source with the commands in each report. All analysis was static or
against locally-built targets owned by the author.
