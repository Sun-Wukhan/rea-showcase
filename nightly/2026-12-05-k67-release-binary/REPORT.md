# RE Nightly: K67 v0.5.0 Linux release binary (release-exposure audit)

**Target:** `k67-linux-amd64` from Navid's own `~/workspace/k67/dist/` (the shipped K67 release set, built 2026-12-01)
**Category:** (e) release-exposure audit of an open-source project's shipped binary: with (a) native-algorithm teardown of the redaction engine
**SHA-256:** `7cc5102088d6e9e8335d13e67611951873f504297a8536efff401cf03eff2feb` · 9,491,733 bytes · ELF64 x86-64, statically linked Go, entry 0x474e60
**Legal basis:** Navid's own shipped artifact (github.com/Sun-Wukhan/k67, public).

## Method / commands

```bash
source ~/workspace/rea-test/rea-env.sh   # REA 6.10.1, Ghidra 12.2, JDK 25
rea inspect-go-binary        k67-linux-amd64
rea inspect-binary-hardening k67-linux-amd64
rea audit-release-exposure   k67-linux-amd64
rea decompile --procedure main.Redact k67-linux-amd64   # timed out at 540 s, see Finding 5
file / readelf -h -S / nm / strings / objdump -d (main.Redact range)
strip on a scratch copy (original untouched) to measure symbol/DWARF overhead
```

## Findings

### 1. The release ships unstripped, with full DWARF: the whole program is recoverable
`file` says it plainly: "with debug_info, not stripped". REA hardening check `stripped: disabled` (basis: SHT_SYMTAB present, evidence `ev_86392fb3a1fbf991acd505e6af6f77530d62f958c15b56a3bbf8231b8217489f`). `nm` recovers **8,844 symbols**, including every `main.*` function with exact addresses: `main.Redact` at 0x6dcfe0, `main.LoadLLMConfig` at 0x6cdd40, `main.postJSON` at 0x6ce1e0, all three provider `Complete` methods. DWARF sections (.debug_info/.debug_line/.debug_ranges) even carry source paths (`github.com/Sun-Wukhan/k67/redact.go`). A scratch-copy `strip` shrinks the binary from 9,491,733 to 6,459,544 bytes: **~32% of the shipped file is symbol and debug data**. Anyone can reconstruct K67's internals from the release alone, no repo needed. Fix: build releases with `-ldflags="-s -w"`.

### 2. Build stamp says `(devel)`: the release binary carries no version identity
REA `inspect-go-binary` (evidence `ev_9c6adef30304b89b2acd49dfdcb344ee17a9e2ac3fd3c446a0239167787c4f5d`) recovers the full build info: Go **1.23.4**, `-trimpath=true`, `CGO_ENABLED=0`, and module `github.com/Sun-Wukhan/k67` at version **`(devel)`**. So the shipped binary cannot tell a user (or a support thread, or `k67` itself) which release it is: it was built from a plain working tree, not a tagged/module build. The same record hands an attacker the exact dependency bill of materials with hashes: bubbletea v1.2.4, lipgloss v1.0.0, golang.org/x/sys v0.27.0, and 11 more: a ready-made CVE-matching list.

### 3. The entire LLM attack surface is readable in plain strings
From `strings` alone (30,397 strings), with zero decompilation:
- Endpoints: `https://api.openai.com/v1` (+ `/chat/completions`), Anthropic `/v1/messages`-style paths with `x-api-key` and `anthropic-version` headers, Ollama at `http://localhost:11434` (+ `/api/chat`).
- Env-var contract: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `K67_LLM_API_KEY`, `K67_LLM_BASE_URL`, `K67_LLM_MODEL` / `K67_MODEL`, plus the exact error strings ("LLM: anthropic selected but no API key found (ANTHROPIC_API_KEY or K67_LLM_API_KEY)").
- Default model name `claude-sonnet-4-5` and `gpt-4o-mini`.
Nothing here is a secret, but it means the provider logic, fallback order, and config file format (`~/.k67/config.yaml`, hand-rolled `parseSimpleYAML` at 0x6cdbc0) can be cloned or probed without ever opening the repo.

### 4. The redaction engine: K67's headline privacy feature: verifies clean from the binary
This is the good-news finding, and it is verified at machine-code level, not from source:
- `main.Redact` (0x6dcfe0, disassembly in `raw/objdump-main-Redact.txt`) is a tight loop over the `main.redactPatterns` slice at 0xa18db0, calling `regexp.(*Regexp).ReplaceAllStringFunc` (0x6aafe0) once per pattern, exactly as designed.
- All six patterns are recoverable verbatim from the shipped binary, in source order: PEM private-key block, `(?i)bearer\s+[A-Za-z0-9._\-]+`, `AKIA[0-9A-Z]{16}` (AWS access keys), `gh[pousr]_[A-Za-z0-9]{20,}` (GitHub tokens), email addresses, and the key:value rule for `password|passwd|pwd|secret|token|api[_-]?key|authorization`. They match `redact.go` in the repo: the shipped binary really does what the README claims, and the ordering comment (Bearer before key:value) holds in the artifact.
- The payload-preview strings are also present ("This is exactly what will be sent. It was redacted locally."), confirming the preview-then-send flow shipped.

### 5. Hardening posture is stock Go: and one REA probe failed honestly
REA hardening (same evidence as Finding 1): **NX enabled**, no RPATH/RUNPATH, but **PIE disabled** (ET_EXEC, the normal Go layout), **RELRO absent**, CET absent: all standard for a Go binary, nothing to fix beyond Finding 1, but worth knowing the release has no ASLR-friendly PIE (Go runtime limitation, not a K67 bug). Separately: REA's Ghidra `decompile --procedure main.Redact` **timed out after 540 s** on this 9.5 MB Go binary and returned "Analysis was cancelled" (raw output kept). The finding above therefore rests on REA's inspect/audit evidence plus `objdump` disassembly of the exact symbol range, not on Ghidra pseudocode. Go binaries are the known slow case for Ghidra's analyser.

## Cool factor

You can hand someone only the release binary: no repo, no source: and within minutes they can name every function, read the privacy engine's regexes, list every dependency with its hash, and map the whole LLM integration. And the audit cuts the other way too: it *proves* the shipped binary matches the source's privacy claims, which is exactly the kind of verification most projects never do on their own releases.

## Profitable angle

1. **One-line release fix with real value:** add `-ldflags="-s -w -X main.version=<tag>"` to the K67 release build. Smaller downloads (~32%), a real version stamp instead of `(devel)`, and no free symbol table for cloners. Same flag pattern drops straight into Terraformer's release process.
2. **Reusable audit recipe:** this exact REA sequence (inspect-go-binary → inspect-binary-hardening → audit-release-exposure → strings) is a 10-minute pre-release gate for any Go CLI. It is also a pickle-sentry-adjacent story: "we audit our own shipped binaries" is interview-grade material and a credible README badge claim, because Finding 4 shows the method can verify a privacy feature in the artifact, not just in the code.
3. **Interview story:** "I reverse engineered my own release and found it shipped unstripped with a (devel) stamp" is a self-audit anecdote that lands well: it shows release-engineering maturity, not just coding.

## Raw outputs

`raw/` in this folder: `rea-inspect-go-binary.json` (ev_9c6adef3…), `rea-inspect-binary-hardening.json` (ev_86392fb3…), `rea-audit-release-exposure.json` (ev_d011fd86…), `rea-decompile-main-Redact.txt` (the timed-out Ghidra run, kept as evidence), `objdump-main-Redact.txt`, `strings.txt`, `urls.txt`, `main-symbols.txt`, `sha256.txt` (all four dist binaries), `binary-help.txt`.
