# RE Nightly 2026-12-21: Terraformer v1.0.5 (terraformer-github-linux-amd64, own shipped binary)

Category: (e) release-exposure audit of an open-source project's shipped binary (Navid's own project)
Companion sample: terraformer-gmailfilter-linux-amd64 from the same release, used for the shared-core comparison.

## What it is
Terraformer v1.0.5 (GitHub release 2026-11-11, "Mixed AWS imports find everything again"), Navid's fork of GoogleCloudPlatform/terraformer, shipped as one binary per provider per platform. The audited asset, terraformer-github-linux-amd64, is 59,080,030 bytes.
SHA-256: 142db4ea6ed85675ad548f6a2e4cdebe6ddd2d6bde8d9bb9988adae58816aa4d (raw/sha256.txt). Gmailfilter sample: e9b76d93081729a68b686f841aef7be99bea087adc1f2eed580cf7b9acdf9656.

## Method / commands
- `rea inspect-go-binary`, `rea inspect-binary-hardening`, `rea audit-release-exposure` (REA 6.10.1, evidence IDs below) on the github binary; `rea inspect-go-binary` also on the gmailfilter binary
- Custom Python pclntab parser (raw/parse_funcs_tf.py) over both binaries; function-set diff
- readelf section accounting, `nm` symbol count, strings scan for build paths and gate text
- Sandboxed behavioural run: `version`, `--help`, `import --help`, `wizard --help` (raw/behaviour-transcript.txt, raw/import-help.txt). No import was run; no credentials were touched.

## Findings

1. **The v1.0.5 release was built from a dirty tree, and the binary says so.**
   REA Go build info (evidence ev_bca1e5d82283c7520edf3142f4404e035dacf932a65fd7dde50684b39833e3b3): go1.25.0, main module stamped `v0.0.0-20261111232657-7e6afaa1936a+dirty`, `vcs.revision=7e6afaa1936a352cba47f342abd428f37fa56a7b`, `vcs.time=2026-11-11T23:26:57Z`, `vcs.modified=true`. The gmailfilter binary carries the identical stamp. The revision matches the release creation time, so CI built the right commit, but with uncommitted changes in the working tree: the shipped binaries cannot be reproduced from the v1.0.5 tag alone, and nobody can say exactly what the `+dirty` delta was.

2. **Unstripped and untrimmed: about 43% of the file is metadata, and it leaks CI paths.**
   `file` reports "with debug_info, not stripped". Section accounting: DWARF `.debug_*` totals 10,695,588 bytes (18.1%), `.symtab` 1,650,000 bytes (2.8%) holding 68,748 symbols, `.gopclntab` 13,247,608 bytes (22.4%). The only ldflags are `-X github.com/GoogleCloudPlatform/terraformer/cmd.version=v1.0.5`: no `-s -w`, no `-trimpath`. Strings recover 36 main-module source paths under `/home/runner/work/terraformer/terraformer/...` plus the full module-cache paths of every dependency. Notable audit gap: REA's own release-exposure audit (evidence ev_42f2147fd029a999db2211dcab9ce1bef0062436619a350321fc4ef371b4c641) returned `no_exposure_observed_in_assessed_checks: true` with `go.build_paths: not_observed`, while the DWARF paths are plainly present. The auditor's Go path check does not read DWARF line data; verified by hand here.

3. **CGO is on, so the binary is dynamically linked and non-PIE.**
   Build settings show `CGO_ENABLED=1`. REA hardening (evidence ev_7902d7d6bef88f99038b9bc6ce8884cf1724c9b2f32ff5aa9a3f6556309d1a0b): PIE disabled (ET_EXEC), RELRO disabled, CET disabled, NX enabled, FORTIFY enabled (via the C library), no RPATH/RUNPATH, stripped disabled. The static, stripped Go releases audited earlier in this series (direnv Dec 20, age Dec 19) avoid the dynamic-linking and symbol exposure entirely.

4. **Every provider binary is 98% the same program, and the release is 22.9 GB with no checksums.**
   The pclntab parse recovered 53,533 functions in the github binary; only 494 (0.9%) belong to `github.com/GoogleCloudPlatform/terraformer`. The gmailfilter binary (52,374 functions) shares 52,256 of 53,527 unique function names with it (97.6%). The github-provider binary still embeds 102 module dependencies, including hashicorp/terraform v0.12.31, aws-sdk-go v1.44.122, cloud.google.com/go, grpc v1.82.0, envoy go-control-plane, and two major versions of go-github at once (v35 and v45). Across the release this multiplies out to 268 assets totalling 22,916,701,850 bytes (22.92 GB), and the asset list contains no SHA256SUMS or checksum file of any kind, so the hashes in raw/sha256.txt could not be verified against a publisher-provided value.

5. **The shipped safety story is dry-run-first, not an interactive confirm.**
   Function map (raw/go-functions-terraformer-github-linux-amd64.txt): `cmd.Import` at 0x1481f40 (5,248 B), `cmd.dryRunSummary` at 0x14834e0 (3,360 B), `terraformutils.bulkImportResources` at 0x1430a20 (6,304 B, the bulk-import engine behind the v1.0.5 headline fix), and `terraformutils/terraformoutput.OutputHclFiles` at 0x1445020 (6,432 B, the largest terraformer-owned function). The new `wizard` command ships with `--dry-run` documented as "validate and print the command, never run it", and the binary carries the string "Dry run for provider %q: nothing was refreshed and no files were written." plus a `--strict` dry-run failure counter. Searched the full function map and string table: no confirmation or prompt function exists in the terraformer-owned packages. The human gate in the shipped artifact is the dry-run/plan workflow, which is a design fact worth stating precisely in any v1.0.6 notes. The version stamp itself works: the binary prints `Terraformer v1.0.5`.

## Fix list for v1.0.6 (all cheap, all in the release workflow)
- Build from a clean tree and fail the release if `vcs.modified=true`; a tag should be reproducible.
- Add `-trimpath -buildvcs=false` and `-ldflags "-s -w -X ..."` alongside the version stamp: removes about 12.3 MB (21%) per binary and all CI path leakage.
- Set `CGO_ENABLED=0` unless a provider genuinely needs CGO: restores a static, PIE-friendly binary and removes the libc dependency.
- Publish a SHA256SUMS asset with the release.
- Longer term: the 102-dependency shared core (including Terraform 0.12.31 and both go-github majors) is why 268 near-identical binaries total 22.9 GB; per-provider dependency pruning is the only fix that moves that number materially.

## Cool factor
This is the K67 audit (Dec 5) pointed at Navid's other flagship, and it caught more: a dirty-tree release stamp, DWARF path leakage that the REA auditor itself missed, and a 22.9 GB release whose per-provider binaries differ by barely 2% of their function sets. Auditing the auditor is part of the story: REA said "no exposure observed" and hand-checking the sections proved otherwise.

## Profitable angle
- Direct: the five-point fix list above is a ready v1.0.6 release-hardening PR for Terraformer, with before/after numbers already measured (21% smaller per binary, reproducible stamp, checksums published).
- Interview story: "I audited my own shipped release with the same REA pipeline I sell, found it was built dirty, and caught the audit tool missing DWARF path leakage" is a stronger credibility story than any third-party teardown in this series.
- QA/DevOps reuse: `vcs.modified` plus a missing checksums asset plus no `-trimpath` is a three-line release-gate checklist that transfers to K67, pickle-sentry, and any Go project Navid ships.

Raw outputs: raw/ (REA JSON x4 including the gmailfilter build-info, both binaries, both full function lists, function-name sets, parser script, sha256.txt, behaviour-transcript.txt, import-help.txt).
