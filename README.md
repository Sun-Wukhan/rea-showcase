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
