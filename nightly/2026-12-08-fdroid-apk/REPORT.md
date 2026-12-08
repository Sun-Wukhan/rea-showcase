# RE Nightly — F-Droid Client 2.0.3 (Android APK)

Date: 2026-12-08 · Category: (g) Android APK from an open-source project
Target: `org.fdroid.fdroid` 2.0.3 (versionCode 2000053), the official F-Droid client APK — GPL open-source, published by F-Droid for its own users.
Source: https://f-droid.org/repo/org.fdroid.fdroid_2000053.apk
APK SHA-256: `dac55a0d17b1edf7e7286b48cfbd70c7c52fbb32a00af062c68830a437c47959` (13 MB, 973 entries, 3 dex files totalling ~20.6 MB)

## Method / commands

- Version discovery: `GET https://f-droid.org/api/v1/packages/org.fdroid.fdroid` → suggestedVersionCode 2000053.
- Installed JADX 1.5.3 (GitHub release zip) into `~/workspace/rea-nightly/tools/jadx`, ran under JDK 25 from the REA env:
  `jadx -j 4 --show-bad-code -d jadx-out fdroid.apk` → 11,951 decompiled `.java` files, 53 decompile errors (normal for Compose-heavy code).
- APK Signing Block parsed by hand in Python (EOCD → central-directory offset → `APK Sig Block 42` footer walk).
- Signer cert extracted from `META-INF/CIARANG.RSA` with `openssl pkcs7 -print_certs`.
- Manifest, `network_security_config.xml` and `backup_rules.xml` read from the JADX-decoded resources.
Raw outputs: `raw/fdroid.apk`, `raw/jadx/` (full decompile + decoded resources), `raw/evidence-summary.txt`, `raw/jadx.log`, `raw/signer.pem`.

## Findings

### 1. The whole store's trust is one JAR signer, pinned on first use (TOFU)
`org.fdroid.index.JarIndexVerifier.getStreamAndVerify()` opens the downloaded `index.jar` with `new JarFile(file, true)` (signature verification on), then `getX509Certificate()` hard-fails unless there is **exactly one** CodeSigner with **exactly one** certificate: "index.jar must be signed by a single code signer". `verifyAndGetSigningCertificate()` also rejects any cert whose encoded form is under 256 bytes. On first contact the cert is stored on the repo record (`org.fdroid.database.Repository.certificate`; its `fingerprint` is the SHA-256 of that cert via `IndexUtils.getFingerprint()`); on later updates the incoming cert must equal the stored cert byte-for-byte, or match a pre-supplied SHA-256 fingerprint ("Expected certificate fingerprint does not match"). The constructor even forbids passing both a full cert and a fingerprint: "Providing a signing certificate and a fingerprint makes no sense." Five well-known third-party repos ship with fingerprints hardcoded in `org.fdroid.repo.KnownReposKt`: IzzyOnDroid, NewPipe, Briar, Guardian Project, microG. No accounts, no CA chain, no expiry check — identity *is* the cert hash.

### 2. The client APK itself is signed v2+v3 by a 2010 SHA-1 cert — and it still verifies as *the* F-Droid key
The hand-parsed Signing Block (4,096 bytes) contains scheme v2 (id `0x7109871a`, 1,524 bytes), scheme v3 (id `0xf05368c0`, 1,524 bytes) and verity padding; v1 JAR signatures are also present (`META-INF/CIARANG.SF` / `CIARANG.RSA`). The single signer cert is self-issued `CN=Ciaran Gultnieks, C=UK, L=Wetherby`, serial `0x4c49cd00`, valid 2010-07-23 to 2037-12-08, signature algorithm `sha1WithRSAEncryption`. Its SHA-256 fingerprint is `43:23:8D:51:2C:1E:5E:B2:D6:56:9F:4A:3A:FB:F5:52:34:18:B8:2E:0A:3E:D1:55:27:70:AB:B9:A9:C9:CC:AB` — the fingerprint F-Droid publishes as its own. A 15-year-old SHA-1 cert remains the root of trust for the entire ecosystem in the Dec 2026 release; continuity of the key, not its modernity, is what the TOFU model actually protects.

### 3. Split-brain network policy: cleartext everywhere, except where it matters
Decoded `res/xml/network_security_config.xml`: the base config permits cleartext and trusts **user-installed CAs** (needed for local, .onion and self-hosted repos), and the `onion` domain is explicitly cleartext-allowed. But a domain-config forces `cleartextTrafficPermitted="false"` **and** Certificate Transparency enabled for `f-droid.org`, `github.com`, `githubusercontent.com`, `github.io`, `gitlab.com`, `gitlab.io` and `amazonaws.com`. Meanwhile `android:allowBackup="true"` in the manifest is neutralised by `res/xml/backup_rules.xml`, which excludes the entire file domain — nothing backs up. Deliberate, layered, and all declaratively auditable in two small XML files.

### 4. Nearby Swap turns the phone into a signed app store of its own
`org.fdroid.fdroid.nearby.LocalRepoKeyStore` generates an RSA keypair on-device and mints self-signed certs (BouncyCastle, `DEFAULT_SIG_ALG = "SHA1withRSA"` — the same dated algorithm choice as finding 2; the HTTPS cert is literally `CN=<device IP address>`). `LocalHTTPD` (a NanoHTTPD subclass) then serves that phone's own signed index and APKs over Wi-Fi or Bluetooth (`BluetoothServer` also embeds NanoHTTPD), with optional HTTPS. The receiving phone runs the peer's index through the same single-signer `JarIndexVerifier` path as finding 1 — the trust model is symmetric, online or fully offline.

### 5. Store-grade blast radius, small exported surface — plus a panic kit
The manifest requests 31 permissions, including the store-defining set: `REQUEST_INSTALL_PACKAGES`, `REQUEST_DELETE_PACKAGES`, `UPDATE_PACKAGES_WITHOUT_USER_ACTION`, `ENFORCE_UPDATE_OWNERSHIP`, `QUERY_ALL_PACKAGES`, `MANAGE_EXTERNAL_STORAGE`. Against that, the exported surface is tight: **zero exported content providers**, and exported activities are essentially the launcher, repo-update, and panic entries. The Guardian Project panic integration is fully present: `PanicResponderActivity` / `PanicActivity`, settings to reset the repo database (`PanicSettingsViewModel.resetDb`), hide the app behind decoy icons (`CalculatorActivity`, `IconCalculatorActivity`), and `ExitActivity.exitAndRemoveFromRecentApps()` ending in `System.exit(0)`.

## Cool factor
An app store with no accounts and no central authority that still works: one certificate, hashed, pinned on first sight, is the entire identity system — and the same code path lets two phones swap signed apps in a field with no internet. The 2010 SHA-1 cert still anchoring it in 2026 is the perfect illustration that in a TOFU system, key *continuity* beats key *freshness*.

## Profitable angle
- **Trust network (direct clone candidate):** `JarIndexVerifier` is a reference implementation of exactly Navid's design — pinned root identity, single-signer enforcement, fingerprint-as-identity, reject-on-mismatch. Its extra guards (exactly-one-signer, exactly-one-cert, minimum cert size, never accept cert+fingerprint together) are a ready checklist for hardening the trust network's snapshot verification.
- **pickle-sentry / release-audit pattern:** the per-domain network-security split (finding 3) and the single-signer + min-size rules are mechanically lintable properties. "Does the shipped artifact's network config force CT/HTTPS for first-party domains while allowing local cleartext?" is a reusable audit rule for K67/Terraformer release checks.
- **Interview-grade story:** "I decompiled the F-Droid client and traced how a 15-year-old SHA-1 certificate still secures an entire app ecosystem, and why that's actually sound under TOFU" — supply-chain security, Android signing schemes v1/v2/v3, and JAR verification in one artefact.
