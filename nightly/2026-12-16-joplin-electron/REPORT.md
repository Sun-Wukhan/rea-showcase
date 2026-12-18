# Joplin Desktop 3.7.24 (Electron app bundle) - RE Nightly 2026-12-16

Category: (c) JavaScript/Electron app bundle, feature investigation
Target: official `Joplin-3.7.24.deb` from github.com/laurent22/joplin releases (v3.7.24, AGPL-3.0, open source)
SHA-256 (.deb): debaf9cfd13bff5fbec8f9d50482a0b03e461f8ac20f9a9ee846fe10a722bc35705
SHA-256 (app.asar): 0a889fd0349d2174e9369e3ffc57b7490b5d4c4fb2669beb6d460c49419005b6
SHA-256 (joplin ELF): 168e008a23f9cfa06d99858bd60f6d9434a928aabebec8f64a79beb95efae6c5

## Method / commands

- `curl -L` the .deb from the GitHub release, `dpkg-deb -x` into `raw/deb-extract/` (no install, no execution of the app).
- Custom Python ASAR parser/extractor (`raw/extract_asar.py`): parsed the 1,690,484-byte ASAR header, extracted 6,304 of 6,350 inventoried files (rest are `unpacked` natives). Verified: extracted `ElectronAppWrapper.js` SHA-256 dcd2260e...da1 matches the ASAR header's own integrity block exactly, so the extraction is byte-faithful.
- REA 6.10.1 (sourced `~/workspace/rea-test/rea-env.sh`):
  - `rea inspect-electron-fuses raw/deb-extract/opt/Joplin/joplin` : Evidence ev_7c84eb354d09158af70dc6275338c9b4c50776a035f51af7064cf8581dc35583
  - `rea analyze-javascript-application app.asar --source-path ElectronAppWrapper.ts --source-path main.ts --detail summary` : Evidence ev_74e15f62e82d1a13157aa2a3f37397b4b904b7fc2fd81aa9d5db6529395727e4 (3,357 nodes examined in scope; REA flags 5,398 inventoried files outside the selected scope, stated as unknown, not absent)
  - `rea audit-release-exposure app.asar` : source maps rated `exposed`, severity medium, confidence observed
  - `rea inspect-binary-hardening` on the 220 MB ELF failed cleanly: REA's 64 MiB input budget (`resource_constraint`, not retryable). Fallback was manual `readelf`: PIE, stripped, GNU_RELRO present, GNU_STACK RW (not RWE), RPATH $ORIGIN.
- Direct source reading of the shipped TypeScript (it ships, see Finding 1) plus targeted greps over the 13 MB `main.bundle.js` and 20 MB `main-html.bundle.js`.

## Findings

### 1. The release ships its own source code: full TypeScript, source maps, and tests inside app.asar
The 224 MB app.asar contains 6,350 files: 663 `.ts` files (391 first-party, outside node_modules), 1,696 `.js.map` source maps totalling about 39 MB, and 135 test files (`*.test.*`, 84 of them `.ts`/`.js` test sources outside the map count). The app's own `package.json`, `jest.config.js`, `playwright.config.js`, `gulpfile.ts`, and `tsconfig.json` all ship too. REA's release audit independently flags `javascript.source_maps` as exposed (medium). For an AGPL project the source is public anyway, so this is not a secrecy leak; the real costs are size (roughly 40+ MB of maps and sources in every download), a perfect attack-surface map (every IPC bridge, plugin API, and sync endpoint with original names and comments), and test fixtures shipping to end users. Contrast with the Dec 5 K67 audit: same pattern, different stack. One `electron-builder` `files` filter is the whole fix.

### 2. Electron fuses are at factory defaults, and ASAR integrity validation is off
REA read the fuse wire at file offset 34,587,776 of the ELF (sentinel, wire version 1, 9 fuses): RunAsNode **enabled**, EnableNodeOptionsEnvironmentVariable **enabled**, EnableNodeCliInspectArguments **enabled**, EnableEmbeddedAsarIntegrityValidation **disabled**, OnlyLoadAppFromAsar **disabled**, EnableCookieEncryption **disabled**, GrantFileProtocolExtraPrivileges **enabled**. In plain terms the binary still honours `ELECTRON_RUN_AS_NODE`, `--inspect`, and `NODE_OPTIONS`, and nothing cryptographically checks the app.asar before loading it, so anyone (or anything) with local write access to `/opt/Joplin/resources/app.asar` owns the app on next launch, with no tamper signal. The runtime itself is current: strings in the ELF give Chrome/148.0.7778.280, Electron/42.11.18, a sharp contrast with WebTorrent Desktop (Dec 9 run), which shipped Electron 10. Joplin keeps the runtime fresh and leaves the packaging hardening undone.

### 3. The main window still runs with nodeIntegration on, contextIsolation off, and @electron/remote enabled
`ElectronAppWrapper.ts` lines 269-274 (shipped source): the main BrowserWindow is created with `nodeIntegration: true`, `contextIsolation: false`, `enableRemoteModule: true`, and line 289 calls `require('@electron/remote/main').enable(this.win_.webContents)`. Any XSS in rendered note content (Joplin renders user and synced Markdown/HTML) is therefore one step from full Node access in the renderer, with the fuse posture in Finding 2 as the only backstop. The codebase knows the safer pattern: secondary `about:blank` windows (line 412) get `nodeIntegration: false` plus a preload, and link navigation is locked down properly (`will-frame-navigate` is intercepted and handed to `bridge().openExternal`, window-open handler denies everything except http(s) to the external browser). The risk is concentrated exactly where the untrusted content is: the main note window.

### 4. E2EE is a versioned, chunked design with 11 methods and a JED header; current defaults are the V1 custom methods, not SJCL
In `main.bundle.js`, `EncryptionService` carries an `EncryptionMethod` enum with 11 values: legacy SJCL 1, SJCL2/3/4, SJCL1a/1b, Custom, and the current KeyV1 (8), FileV1 (9), StringV1 (10), StringKeyV1 (11). Constructor defaults: strings use StringV1, files FileV1, master keys KeyV1. Every encrypted item starts with a self-describing header (template v1: `encryptionMethod` as a 2-byte int plus `masterKeyId` as 32 hex chars, validated by the `JED\d\d` header-identifier check), then encrypts in fixed chunks: 5,000 bytes for strings and keys, 131,072 bytes (128 KiB) for files, so a huge note never loads whole into memory and each chunk fails independently. Master keys are kept in two Maps (encrypted vs decrypted/plaintext) and the service mints a 36-byte encryption nonce at startup. Underneath, the newer code path is WebCrypto: PBKDF2 key derivation feeding AES-GCM encrypt/decrypt helpers (`pbkdf2Raw`, `encryptRaw` in the bundle). The master-key password itself is stored via keytar into the OS keychain, but only where `platformSupportsKeyChain()` is true: Windows and macOS, non-portable builds (`main-html.ts` lines 77-82); on Linux the keychain silently degrades to null. That platform asymmetry is the kind of detail you only learn from the shipped artifact, not the docs.

### 5. The bundle quietly ships an on-device AI stack: ONNX Runtime, Hugging Face Transformers, Whisper, and Tesseract
`app.asar.unpacked` carries native `onnxruntime-node` (35 MB unpacked), `sqlite3`, `sqlite-vec` (vector search over notes), and `keytar`; the ASAR itself bundles `@huggingface/transformers` 4.2.0 including the full Whisper model code, `resources/build/` ships Tesseract.js OCR, and settings in the bundle expose `voiceTyping.*` (with a `whisper-tiny` model reference), `ocr.*`, and an `ai.*` surface. A new `services/aiStatusBridge.ts` wires a Joplin Cloud AI allowance into the UI: when usage exceeds the monthly allowance it silently degrades to a reduced-quality model and shows a rate-limited toast (once per local calendar day, with careful DST-safe same-day logic in the shipped source). So Joplin is mid-pivot: local-first transcription/OCR/search on device, metered cloud AI on top.

## Cool factor
A notes app whose shipped installer contains its own full source tree, its test suite, a 11-generation archaeology of its encryption formats (you can read SJCL-era and AES-GCM-era code side by side in one bundle), and a dormant Whisper transcription engine. It is also a clean before/after against the Dec 9 WebTorrent run: same REA playbook, opposite runtime hygiene, same packaging hygiene.

## Profitable angle
- For pickle-sentry / release audits: this is a ready-made Electron checklist with receipts: flip the six fuses, turn on ASAR integrity, strip `.ts`/`.map`/tests from the ASAR, and check `webPreferences` in the wrapper. Every check here is automatable against any shipped Electron app, which is exactly the release-exposure audit product shape.
- For the trust network: Joplin's E2EE header design (versioned method id + key id in a tiny self-describing header, fixed-size chunking, per-format migration enum) is a proven, boring pattern worth copying for encrypted payload envelopes instead of inventing one.
- Interview-grade story: "I verified my ASAR extraction against the archive's own SHA-256 integrity blocks, then read the fuses out of the ELF at a byte offset" is a complete, credible RE narrative in one sentence.

## Raw outputs
`raw/` holds: `joplin.deb`, `deb-extract/` (full .deb tree), `asar-extracted/` (6,304 files), `extract_asar.py`, `sha256.txt`, `rea-fuses.json`, `rea-hardening.json` (the size-limit refusal), `rea-js-summary.json` + `rea-js-evidence.json` (87 MB Evidence bundle, id above), `rea-audit.json`, and the `.err` logs.
