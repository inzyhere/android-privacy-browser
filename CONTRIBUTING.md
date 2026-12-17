# Contributing to Inzy

Read [license status](LICENSE) and the [security policy](SECURITY.md) first. The contribution proposal is a draft. Do not assume it grants redistribution rights. Identify authorship and license terms for new code, patch excerpts, lists and media.

Keep original Android code under `android/`. Changes to upstream Chromium belong in an ordered diff under `patches/` based on the exact revision in `upstream.lock.json` with preceding patches applied. Keep generated sources and large dependency checkouts outside this repository. Include tests for regular and private profiles, unavailable services, revoked permissions and navigation changes when relevant.

Run the [README checks](README.md#source-checks). Describe the behavior, reproducible test steps and any unverified device results. Redact URLs, profiles and personal data. Do not attach signing keys, secrets, generated APKs or private history. Public contributions and distribution require an adopted licensing policy.
