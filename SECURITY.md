# Security reporting

Development builds have no production support or guaranteed update schedule. Do not use them for sensitive accounts. A Chromium pin locks a revision and requires a maintainer to pick up upstream security fixes.

Report a security problem privately to a repository maintainer using GitHub private vulnerability reporting if available, or a private channel already agreed with the maintainer. If you cannot reach one, request a private contact without posting the vulnerability. Never include real credentials, session cookies, signed media URLs, browsing profiles, personal traces or signing material.

Include the source revision, build type, Android version, device family, affected setting, expected behavior and a minimal reproduction with synthetic data. Keep details private until a fix is available. Follow upstream coordinated disclosure procedures for upstream defects.

Before release, check the Chromium and V8 pins against current security advisories, update critical dependencies, verify both package and signer, run the device checklist and test upgrades. Keep signing secrets separate from source and compilation jobs. Stop distribution if the signing key or build provenance is uncertain.

## Updating the engine

During active releases, monitor Chromium Android advisories, upstream fixes and the patch projects for each release and urgent out-of-band updates. Triage actively exploited issues immediately. Pause recommendations for affected builds when no safe update is available.

For each update, record the affected versions, upstream fix and reason for changing each pin. Verify checksums and gitlinks, review newly excluded patches and rerun the source, signing-fixture and device checks. Review network traffic, web compatibility, private-profile isolation, extension permissions and download handling. Check that upgrades retain the expected certificate and increase the Android version code. Publish the fixed version, upstream security references, checksum and any remaining exposure with release notes. A pinned Chromium build receives security fixes only through new Inzy builds.
