# Phase 1: baseline and dependency audit

> Historical checkpoint. For the integrated browser, use the [current Buildkite command](arm64-test-build.md#buildkite) and [feature guide](features.md).

Reviewed 2026-12-17 against private main `c3fd0684b25e6c0dd557909ec081a0acdcf7a4b0`, [the owner-approved architecture](inzy-blueprint.md) and the exact revisions in [upstream.lock.json](../upstream.lock.json). This is an engineering checkpoint, not release clearance. The browser's final name is undecided.

## What is in the baseline?

| Surface | Evidence | Next proof or implementation |
|---|---|---|
| Native Chromium/Blink/V8 | Buildkite #7 verified the isolated ARM64 APK, signature, package and SHA-256. The owner installed it on OPPO CPH2665 (Android 16). | Repeat on the first meaningful new candidate; the historical APK is not a production package. |
| Chrome Web Store | The owner installed, pinned and used uBlock Origin Lite on the OPPO. Build tooling excludes the bundled Titanium companion CRX and does not opt out of Chromium's extension safeguards. | Verify a restart, explicit site grants and no access in private tabs unless enabled. Keep the Store page's extension access restriction. |
| Home & toolbar | Upstream has a local new-tab path and a Most Visited tile provider; upstream patches default off popular tiles and misleading cards. The device still ran the inherited interface. | Keep one top omnibox, eight locally ranked slots, no fallback promotional/popular tiles, no logo or duplicate search field. Omit unused slots for a fresh profile. Verify no private or cleared history reaches the grid. |
| Built-in filtering | The CI build froze and packaged the three list inputs below. Pinned Vanadium patch 0205 enables the network-filter preset for all sites; patch 0204 suppresses the per-site filter UI. | Do not rebuild the filter engine. Restore/add a visible, scoped site control on the existing content-settings path; prove an ordinary allowed request, a blocked rule, an affected-only exception, then reset. Test with the extension disabled. |
| HTTPS and cross-site cookies | Pinned patches 0126 and 0086 set HTTPS-only and third-party blocking defaults at source level. | Verify defaults on a fresh profile and certificate-error handling, cookie restrictions and exception scope. These do not establish fingerprinting or URL-cleaning coverage. |
| No account and no telemetry | Pinned patches 0092 and 0079 default sign-in and crash/metrics reporting off. | Audit actual first-run/settings routes and traffic before claiming there is no account prompt, no telemetry, or no unintended third-party connection. |
| App labels/identity | Private main includes the source-only temporary label overlay. | Do not fix a name or icon permanently. Installed APK remains the Titanium-branded test baseline. |
| Local classifier, downloader/player and extras | No product-specific implementations in this repository; no approved model, training data or Media3 pin. | Phases 3–5. Don't claim local AI, different filter modes, media detection/quality picker, user scripts or portable encrypted backup today. |

**Phase 2 entry point:** use pinned Chromium's [NewTabPage](https://github.com/chromium/chromium/blob/dddaafb376caed960222ec039fe068737c3bb2db/chrome/android/java/src/org/chromium/chrome/browser/ntp/NewTabPage.java), NewTabPageCoordinator, and [MostVisitedSites/TopSites](https://github.com/chromium/chromium/blob/dddaafb376caed960222ec039fe068737c3bb2db/components/ntp_tiles/most_visited_sites.cc). That provider can use more than local history (e.g., popular tiles); check the selected source rather than just using a maximum count of eight. Keep private tabs separate and retain search focus/accessibility when removing the fake omnibox. Do not introduce a second history store. [Quetta's public Android page](https://www.quetta.net/products/android) and the owner's screenshots are functional references, not evidence of their internal implementation or permission to copy assets.

## Dependency and release ledger

| Component | Evidence and release action |
|---|---|
| Chromium | [Pinned top-level license](https://github.com/chromium/chromium/blob/dddaafb376caed960222ec039fe068737c3bb2db/LICENSE) is BSD-style; inspect the shipped dependency licenses separately. Generate a dependency/notice inventory from the actual GN/DEPS and APK, including native libraries, codecs, Java dependencies and assets. A top-level license is not a complete inventory. |
| Vanadium | [Pinned patch license](https://github.com/GrapheneOS/Vanadium/blob/f776abbd70ba23ec3f1b4943254455f288e70e02/LICENSE) specifies GPL-2.0-only with documented exceptions. Trace individual files; keep notices and prepare corresponding source and build instructions for distribution. |
| Titanium | [Pinned license](https://github.com/jqssun/android-titanium-browser/blob/bb64dfe8acd06967aeaaf2a71d05a5b23f7987ae/LICENSE) includes GPLv2. The build uses reviewed derivatives of its scripts. Do not apply proposed source-available restrictions to work to which upstream terms apply. Leave custom contributor/product terms unadopted pending review. |
| EasyList / EasyPrivacy | [Publisher licensing page](https://easylist.to/pages/licence.html) identifies dual GPL-3.0-or-later / CC BY-SA 3.0-or-later licensing unless noted. Determine the terms for the exact shipped snapshots and compiled data; preserve notices and satisfy applicable attribution/share-alike. Do not assume a GPLv3-only selection is compatible with GPLv2-only work; review the data/source boundary. |
| Anti-adblock input | Downloaded from the separately hosted Adblock Plus URL in the upstream build. Exact bytes are known, but the rights for that input and any exceptions were not independently determined. Clear provenance and terms or omit it from the release input and rerun filter regressions. |
| Classifier / Media3 | No pins or license inventory yet. Select locally usable licensed code/data and Media3 modules, avoid telemetry, and document training/validation inputs, codec scope and shipped notices before inclusion. |
| Signing and releases | #7 has a verified test signature, not release signing or an update continuity guarantee. Keep production keys outside source/PR workflows, create a signed/verified update path and match each released binary to its corresponding source and dependency inventory. No public export or release yet. |

### Historical build #7 filter snapshot lock

These entries were read from the completed Buildkite #7 snapshot job's manifest, not fetched afresh. They record exact inputs, not legal clearance:

```json
{
  "antiadblockfilters.txt": "6848bde668ce702b141abded7e2e32661b47ff67c44cbbee6315015ffab4fd42",
  "easylist.txt": "c564162483d5635c2eedaed7cd535bce577023d82bc7fc3acb8db30f88e3ec55",
  "easyprivacy.txt": "7e8ce223f8ce2197de9d81550213e60c9f33af26c0b09c61f2acd53ec0e2d191"
}
```

Before public distribution: resolve the complete license and media/dependency inventory, verify source/export history and secret scanning, establish a sustainable free build/update path, then run Android privacy and compatibility tests. Lack of release clearance does not block a source-only Phase 2 change.
