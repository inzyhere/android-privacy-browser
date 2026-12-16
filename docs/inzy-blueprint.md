# Android browser: final architecture and implementation blueprint

**Accepted product specification, 2026-12-17.** The top-address-bar decision supersedes the earlier bottom-bar concept. Product naming is not final: Inzy is a working label only; Indster was an earlier test label. Buildkite #7 remains a private, installable proof of the Chromium baseline, not a release or evidence that the roadmap is implemented. The owner confirmed uBlock Origin Lite works on the OPPO CPH2665 (Android 16).

## Architecture and budget

- Working label: **Inzy**; permanent product name is undecided. Do not adopt final branding, reserve a public name or pick a release filename until the owner chooses. First release is Android only; no desktop work.
- Native Chromium, Blink, V8 and native Chromium Android UI. Preserve sandbox, certificate checks and existing extension work; Chrome extensions are subject to compatibility.
- Built-in network filtering and local intelligence. Media playback uses Android Media3. No project backend, external AI service or paid hosting, runners or subscriptions. Capital budget: **$0**.
- Target ARM64 first; ARMv7 and x86-64 later only if supported by the pinned engine.
- Primary distribution: signed GitHub Releases plus Obtainium. Hybrid GitHub Actions CI is the intended long-term architecture.

## Phase 1: audit and release prerequisites

See the [baseline and dependency audit](phase-1-baseline-audit.md) for evidence and open release gates.

Inventory existing Chromium, Vanadium and Titanium patches, dependencies, filter data and prospective model assets; distinguish inherited features from local changes and validate against Quetta-inspired requirements without copying Quetta assets. Audit attribution, redistribution and corresponding-source obligations. Keep private development history private. Document the evidence, implementation gaps and the privacy/security and regression gates before expanding feature scope.

## Phase 2: minimal native Android interface

- One **top** address/search bar, tab counter and three-dot menu. Show a contextual video download button only when eligible media is detected.
- Eight dynamically populated frequently visited sites on the home screen; calculate and store that history locally. Do not use private activity for suggestions. No homepage logo, duplicate search box, promotions or sponsored cards.
- System, Light and Dark themes, accessible contrast and tap targets. Ordinary tabs, private browsing, bookmarks, history and downloads stay easy to reach.

## Phase 3: Inzy Privacy Protection

- Native network ad and tracker filtering with EasyList, EasyPrivacy and compatible hosts rules. Add cosmetic filtering to hide leftover ad containers and empty spaces; consent popup filtering is optional.
- Recognized tracking URL parameter removal, fingerprinting resistance, HTTPS upgrades and cross-site cookie protection. Preserve per-site exceptions, clear controls and strict certificate/error handling.
- Give users Standard, Strict and Custom modes. Use a lightweight on-device classifier as a supplement to deterministic rules. Gate any default enablement on false-positive, site-breakage, memory and latency results. No browsing data leaves the device for analysis.
- Verify independent blocking with extensions absent or disabled and normal traffic preserved; test HTTPS fallback, exception scope, cookie isolation, and private mode. Verify site grants and restart behavior for extensions separately.

## Phase 4: video downloader, player and playlists

- Detect eligible media using Chromium's networking layer. Support MP4, WebM, MKV and compatible non-DRM HLS/M3U8 remuxing to MP4. Explain DRM and unsupported formats; do not circumvent protection.
- Provide resolution choice when available, size estimates, editable filename, background transfers, supported resume, and parallel transfers. Download destination: Ask every time or Choose default folder.
- Use Media3 for picture-in-picture, background audio, playback speed and subtitles. Local playlists support webpage links and downloaded files.
- Validate integrity, duplicate handling, low storage, restart/resume and track/format compatibility using authorized test media.

## Phase 5: optional Android extras

Reader mode, one-tap browsing-session clearing, user-script manager with explicit website permissions, optional dark rendering for webpages, custom search engines, local bookmarks/history, and extension management and permissions. Add portable encrypted local backup/restore using password-protected authenticated encryption. Exclude incognito data, authentication cookies and active sessions; test wrong-password and tampering failure paths. Do not bundle extras that are not needed for browsing.

## Phase 6: hybrid CI, security and distribution preparation

- Standard public GitHub-hosted runners: lightweight patch checks, source validation (Java, Python, native), unit tests, filter and dependency/license checks. Do not assume standard runners can compile Chromium. Keep protected signing outside untrusted PR jobs.
- Design a manually dispatched, trusted Chromium job for a suitable donated or existing Linux self-hosted machine (~32 GB RAM, 250–300 GB available SSD). Keep PRs isolated, pin dependencies/engine, and verify APK provenance, package, ABI and hash before signing. No stable zero-cost release builder is secured. Build #7 used a limited no-card Buildkite trial; do not count that as ongoing capacity.
- Draft release notes and security-update policy. Plan GitHub Pages docs/privacy policy and Obtainium-compatible signed GitHub releases with SHA-256 checksums. Keep signing keys out of history and public repos. No workflow, runner or publishing change is needed merely to adopt this document.

## Phase 7: compilation, device tests and signed release

Produce a SHA-pinned APK, install and run it on ARM64 Android, validate extension behavior, privacy rules, website compatibility, downloads, memory, accessibility and incognito isolation. Verify signing, update path and Obtainium ingestion before publishing. Later ABI support is conditional, not a release requirement.

## Source and contribution model (proposed; not adopted)

Keep this development repository and its history private. Prepare a separate reviewed public export (proposed name `inzy-browser`, not reserved) only after the license/attribution and secret-history gates; include `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, `PRIVACY.md` and third-party notices. Never export the private history, signing keys, or credentials.

The requested source-available terms are a **legal-review draft for independently licensable original Inzy work only**: allow reading, contribution/test builds, contribution forks, pull requests and official APK installation; proposed restrictions on reuse in another browser, independent modified releases, commercial redistribution and branding reuse. Contributor terms should allow Inzy to incorporate, maintain and distribute accepted work. Do not adopt or apply extra restrictions to GPL-covered/other upstream code; corresponding-source and license obligations take precedence. Map the boundary with legal review before deciding what terms can apply or releasing any export. [Pinned Titanium license](https://github.com/jqssun/android-titanium-browser/blob/bb64dfe8acd06967aeaaf2a71d05a5b23f7987ae/LICENSE). GitHub Releases + Obtainium are the plan; do not assume a source-available release is eligible for F-Droid or IzzyOnDroid.

Each phase gets separate commits and regression tests. Preserve the verified baseline while work is staged. An APK build, ZIP download, or one working extension is not evidence that all planned features are complete.
