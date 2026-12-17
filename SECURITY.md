# Security reporting

Development builds have no production support or guaranteed update schedule. Do not use them for sensitive accounts. A Chromium pin locks a revision and requires a maintainer to pick up upstream security fixes.

Report a security problem privately to a repository maintainer using GitHub private vulnerability reporting if available, or a private channel already agreed with the maintainer. If you cannot reach one, request a private contact without posting the vulnerability. Never include real credentials, session cookies, signed media URLs, browsing profiles, personal traces or signing material.

Include the source revision, build type, Android version, device family, affected setting, expected behavior and a minimal reproduction with synthetic data. Keep details private until a fix is available. Follow upstream coordinated disclosure procedures for upstream defects.

Before release, check the Chromium and V8 pins against current security advisories, update critical dependencies, verify both package and signer, run the device checklist and test upgrades. Keep signing secrets separate from source and compilation jobs. Stop distribution if the signing key or build provenance is uncertain.
