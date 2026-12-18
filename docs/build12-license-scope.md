# Build #12 preliminary license-scope inventory

Private review evidence for the source snapshot `502c428ac0946ff6179125186347994d1694d5f3`. This file does not adopt a license or certify redistribution.

## Direct observations

- 16 patch files contain 120 diff sections; this counts sections, not unique files. None of these patches can be blanket-classed as independently owned based on a missing header. The existing notices specifically identify `patches/01-phone.patch` as drawing from Titanium.
- 19 Android/page overlay files have no explicit license header in this snapshot. They are candidates for authorship review, not an approved set for custom terms. `android/chromium/ImportTarget.java`, `android/inzy/AudioService.java`, `android/inzy/PlayerActivity.java` directly import Chromium or Media3 APIs. Other overlays can still be packaged into the same work.
- Keep pinned upstream licenses and exceptions. Review the exact packaged Media3/Chromium dependency graph, not just imports. Review generated filter outputs and weights against the [EasyList input terms](https://easylist.to/pages/licence.html).

## Patches to trace against their upstream bases

| Patch | Diff sections |
| --- | ---: |
| `patches/01-phone.patch` | 19 |
| `patches/02-extensions.patch` | 7 |
| `patches/03-filter.patch` | 7 |
| `patches/04-browser.patch` | 15 |
| `patches/05-inzy.patch` | 16 |
| `patches/06-settings.patch` | 18 |
| `patches/07-hardware-privacy.patch` | 3 |
| `patches/08-media-lifecycle.patch` | 1 |
| `patches/09-quiet-home.patch` | 2 |
| `patches/10-end-private-session.patch` | 4 |
| `patches/11-quick-clear.patch` | 5 |
| `patches/12-default-browser.patch` | 1 |
| `patches/13-import-bridges.patch` | 5 |
| `patches/14-import-settings.patch` | 3 |
| `patches/15-default-prompt.patch` | 3 |
| `patches/16-search-actions.patch` | 11 |

## Release decision

Keep the restrictive proposal limited to independently owned material only if combined-work review confirms it can be separated. If that review finds components must be distributed together under GPL-compatible terms, decide whether to adopt compatible terms for those components or redesign/separate them before distribution. Do not silently relicense, assume authorship, apply a restrictive license to GPL-covered material, or treat Build #12 as the production candidate. See [launch readiness](public-launch-readiness.md) and [current license status](../LICENSE).
