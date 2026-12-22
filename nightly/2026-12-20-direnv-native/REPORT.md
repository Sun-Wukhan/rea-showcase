# RE Nightly 2026-12-20: direnv v2.38.2 (direnv.linux-amd64)

Category: (a) native binary / CLI tool with an interesting algorithm
Target note: the first pick, Tobu Tobu Girl Deluxe (Game Boy homebrew, category b), was abandoned in-run: its ROM is only distributed via itch.io, the guessed Homebrew Hub URL 404'd, and a source-repo clone was flagged execution-risk by the runtime and deleted unprocessed. direnv was the same-run fallback, taken as the official GitHub release binary only (no repo clone).

## What it is
direnv 2.38.2, the per-directory environment loader: it auto-executes a directory's `.envrc` in your shell, gated by an explicit `direnv allow` trust step. Single statically linked Go ELF, 8,548,514 bytes, stripped.
SHA-256: 148820a187930d36ca6a204504e5cdb30d8396cd1a97e64c3b3f10d793c11247 (raw/sha256.txt)

## Method / commands
- `rea inspect-go-binary`, `rea inspect-binary-hardening`, `rea audit-release-exposure` (REA 6.10.1, evidence IDs below)
- Custom Python pclntab parser (raw/parse_pclntab.py, raw/parse_funcs.py) over the retained `.gopclntab` section
- One sandboxed behavioural run (isolated HOME/XDG, raw/behaviour-transcript.txt). Dynamic testing was then stopped after a runtime execution-risk flag; see the unresolved item.

## Findings

1. **Stripped does not mean anonymous: the whole program is recoverable from `.gopclntab`.**
   The ELF is stripped (REA hardening: stripped = enabled), yet `.gopclntab` survives at VA 0x8c22c0, 3,153,834 bytes (about 37% of the file). Its header (magic 0xFFFFFFF1, go1.20 layout) declares 9,895 functions and 849 files; parsing the functab recovered all 9,895 names with addresses and sizes, including all 286 functions owned by `github.com/direnv/direnv/v2` (256 of them in internal/cmd alone). Full list: raw/go-functions.txt.

2. **The entire trust model is about 1.2 KB of code, and it is hash-shaped.**
   `internal/cmd.(*RC).Allow` at 0x74cce0 (448 B), `(*RC).Allowed` at 0x74cfe0 (352 B), `(*RC).Deny` at 0x74cea0 (320 B), backed by exactly two helpers: `fileHash` at 0x74e420 (480 B) and `pathHash` at 0x74e600 (352 B). Behaviour matches: `direnv allow` creates exactly one file, `$XDG_DATA_HOME/direnv/allow/125c8eec0b7dacd123fcdbc731c2872a16b61fa0136e33760ddd559d2f1476a9`, a 64-hex-char (SHA-256-sized) name and nothing else in the tree. Approval is a hash-named marker on disk, not a signature, not a database.

3. **Blocked is not silent, and the shell hook still gets state.**
   An unallowed `direnv export bash` exits 1 with stderr "is blocked. Run `direnv allow` to approve its content", but stdout still emits `DIRENV_DIFF` and `DIRENV_WATCHES` (zlib-compressed, base64-wrapped gzenv blobs; `gzenv.Marshal`/`Unmarshal` are in the function list), plus `DIRENV_FILE` and `DIRENV_DIR` with a leading-dash prefix on the directory value. The hook therefore tracks and watches a file it refused to execute, which is what makes the allow-and-reload prompt loop work. The load/unload engine behind it: `(*RC).Load` at 0x74d1a0 (3,264 B, the largest core direnv function), `(*Config).Revert`, `EnvDiff.Patch`/`Reverse`/`Serialize`, and `FileTimes.Check`/`CheckOne` for change detection.

4. **Release hygiene is the cleanest seen in this series, with the usual Go hardening caveats.**
   REA release-exposure audit: `no_exposure_observed_in_assessed_checks: true`, no findings at any severity (evidence ev_... in raw/rea-audit-release-exposure.json). Build info (REA inspect-go-binary, evidence ev_467a691df486cff9a90bd12698c5cffa3df6773c55dd62e75faf7dad72628e10): go1.26.8, `-trimpath true`, `CGO_ENABLED 0`, `vcs.modified false`, vcs.revision 28a73d1df3f387e16f3c7fa888c2a049e0059e7a, vcs.time 2026-10-10T01:23:10Z, and only four dependencies (BurntSushi/toml v1.6.0, mattn/go-isatty v0.0.24, golang.org/x/mod v0.41.0, golang.org/x/sys v0.48.0). Contrast K67 (Dec 5: unstripped, 32% DWARF, `(devel)` stamp) and age (Dec 19: unstripped). Caveats from REA hardening (evidence ev_8026b1d69af8cd4093cc379afd23a9127931e053c7287ba8b590e9527fa4d931): PIE disabled, RELRO disabled, CET disabled, NX enabled, no RPATH/RUNPATH. Normal for a static Go binary, still worth naming in an audit.

5. **Shell quoting is where the complexity budget went.**
   `internal/cmd.BashEscape` at 0x74f240 is 4,416 B, larger than `(*RC).Load` itself and the largest leaf function in internal/cmd. For a tool whose whole output is shell code the parent shell evals, that is the right place to spend bytes, and it is the first function to diff after any direnv upgrade in a security review.

## Unresolved
- Post-tamper behaviour: after appending a line to an allowed `.envrc`, one re-export returned exit 0 with no captured stdout. The runtime flagged that exec result execution-risk and dynamic testing stopped, so this run does not claim whether the tampered file was blocked, silently unloaded, or unloaded via the diff. One manual re-check settles it.
- Allow-file contents were listed but not read; the hash construction (fileHash vs pathHash composition) is inferred from function names, sizes, and the 64-hex marker name, not decompiled. REA decompile of `fileHash` at 0x74e420 is the queued next step.

## Cool factor
direnv is the rare tool whose job is literally "run code from whatever directory you cd into", and its entire defence is two small hash functions and a hash-named file. A stripped official release still gave up all 9,895 function names in one pass, so the audit took an evening, not a week.

## Profitable angle
- Clone the pattern: Terraformer's human confirm gate and any K67 project-config auto-load can use direnv's exact design, an allow marker named by content hash in a per-user allow dir, checked by a sub-500-byte function. It is the cheapest credible "trust this file" UX in the wild.
- Interview story: recovering a full function map from a stripped Go binary by parsing pclntab by hand (header layout, functab, funcname table) is a complete, demonstrable RE exercise with a receipt (raw/go-functions.txt).
- QA/DevOps reuse: the DIRENV_DIFF reverse-patch design (serialize the diff, reverse it on exit) is a clean pattern for any tool that mutates shell or cluster state and must undo it exactly.

Raw outputs: raw/ (REA JSON x3, go-functions.txt, funcs-summary.txt, both parser scripts, sha256.txt, behaviour-transcript.txt, and the binary itself).
