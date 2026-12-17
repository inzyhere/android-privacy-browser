# Phase 2: native browsing UI checkpoint

> Historical checkpoint. For the integrated browser, use the [current Buildkite command](arm64-test-build.md#buildkite) and [feature guide](features.md).

The first change limits what the Android native Most Visited JNI bridge returns, using Chromium's existing ranked data. It admits at most eight HTTP(S) Top Sites entries with a positive recorded visit count. This excludes native popular/enterprise/custom/homepage entries and unvisited prepopulated pages; it does not add a new history store or touch Web Store extension paths. Chromium's factory does not create a MostVisitedSites instance for an off-the-record profile.

This is a **source-only** increment. It does not guarantee all rendered New Tab Page tiles are history-only: other UI code can add shortcuts after this callback, and the upstream history service may include past search URLs. Follow-up work: audit the Java tile insertion and native-vs-WebUI route, remove any promotional/personal-query suggestions, keep one top omnibox and remove the duplicate NTP search/logo without breaking focus/accessibility. Validate clearing history, private mode, fresh profile without filler, rendering at eight, theme changes and process restart on Android before calling the home screen done.


## Repeat searches and Android shortcut layouts

The same guarded pre-GN overlay now skips the separate repeated-query request on Android. Ordinary history ranking and Chromium's existing current-provider search-results exclusion remain unchanged. Desktop retains the upstream feature check. The native Java NTP uses the default Aurora V2 layout instead of the inside-grid AI Mode tile or beside-grid shortcut. This is not a blanket removal of all provider controls or promotional modules.

Verify the first render after updating an existing profile (an old Top Sites cache may temporarily contain previously generated query tiles), changed or custom search providers, fresh and cleared history, private-tab isolation, and visible controls on Android. Remaining: top omnibox and duplicate search/logo, other NTP module and alternate route review, and themes. No APK or runtime verification in this change.


## Native toolbar placement

The Android browser now takes Chromium's native top-toolbar path regardless of a legacy bottom preference. Main Settings and Appearance use the same eligibility gate, including their search indexes, so they do not advertise an inactive position setting; the previous preference is not deleted or migrated. The policy does not remove bottom browser controls used for other purposes or change address-bar behavior in the page. The New Tab Page duplicate search box/logo still needs a separate focus and accessibility pass. Verify live layout, rotation, keyboard focus, long-press, tab switcher, settings search, and a profile upgraded from a bottom-position build before device sign-off.


## Native New Tab page without a provider logo

The regular native New Tab page no longer starts its logo/Doodle coordinator or treats the search provider as having a display logo. This keeps the logo stub uninflated and uses Chromium's built-in no-logo spacing while preserving the selected provider, search routing and its identity in the address bar. The duplicate search box is deliberately unchanged in this slice.

For the next slice, keep the top omnibox on the regular toolbar drawing/focus path instead of asking it to animate toward a hidden fakebox. Review both ToolbarPhone animation modes and the toolbar's New Tab delegate before hiding the in-page view; check keyboard and TalkBack access. Verify that no logo or blank logo space appears on Android with different default providers and on rotation.
