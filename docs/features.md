# Features and limits

## Design references

Quetta publicly describes [ad blocking](https://www.quetta.net/features/ad-blocker), [privacy protection](https://www.quetta.net/features/privacy-guard), [video downloads](https://www.quetta.net/features/video-downloader) and [playlists](https://www.quetta.net/features/playlist). These pages describe user-facing behavior. They do not establish how Quetta trains a model, intercepts requests or handles media internally. Inzy uses its own implementation and Chromium’s native Android screens. No Quetta code, branding or model is included.

## Protecting a page

Chromium converts pinned EasyList and EasyPrivacy rules and third-party tracker rules from the local hosts list into a native network filter. An uncompressed asset is indexed locally, asynchronously on first use. Use **Allow ads and trackers here** to change the current origin’s ads permission and reload. **Block ads and trackers here** restores blocking. This is a site exception, separate from the global page protections. Filter changes require a new build.

**Settings → Privacy protections** applies on future loads. The same control in **Privacy and page tools** reloads the current page. Standard hides simple generic ad selectors and removes known tracking parameters from eligible top-level loads. Strict adds an experimental, local token classifier built from pinned selectors and ordinary vocabulary. Custom lets you choose each option independently, including limited consent overlay hiding. Classification examines at most 250 candidate slots and visits up to 2,000 elements per document, including additions in the first ten seconds. The model tests use synthetic examples with the pinned filter weights. Broader website testing is still required. Hiding an overlay makes no consent choice. Turn off cosmetic filtering if a site stops responding. These filters omit many advanced rules and can miss ads or hide legitimate content.

The tracking cleaner preserves raw query values and skips recognized signed or authentication links. It does not cover every navigation or signing scheme. HTTPS-only mode, third-party cookie restrictions, reduced language exposure, WebRTC restrictions and site isolation come from the upstream patch set. Inzy caps the reported processor count and memory estimate at four each and hides the WebGL debug renderer extension. These changes can affect performance decisions and may be distinguishable. They do not prevent every form of fingerprinting.

**Safety check** reports screen lock, HTTPS mode, third-party cookie settings, link cleanup, saved script count and inspection status locally. It performs no password leak, malware or update scan.

## Tools and downloads

1. Use the contextual video button when it appears. Alternatively, open a permitted HTTPS video page and choose **Privacy and page tools → Page videos**. The browser inspects page elements and response types observed by Chromium. A supported HTTPS response can be identified even without a filename extension. The picker shows the format, host and item number without the URL path or query. Choose a source to request its size or available HLS variants. A displayed HLS size is an estimate. The download prompt allows renaming.
2. Direct download support covers public HTTPS MP4, WebM and MKV URLs. M3U8 support covers selected unencrypted, complete VOD playlists with compatible muxed AVC/AAC segments. Two saves can run concurrently. The foreground notification lets you cancel each separately. HLS uses up to three segments in parallel per save and Android media APIs to remux supported material. During a running save a direct transfer can resume with a matching strong ETag and byte range. A process restart requires starting the save again.
3. Live, encrypted, DRM-protected, separate audio renditions, byte-range playlists, redirects and credential-dependent downloads are unsupported. The downloader does not use browser cookies. Some pages expose only blob URLs. Download only material you are authorized to save.
4. Pick a document or set a regular browsing download folder. Files can outlive private tabs. **Playlists** stores page links or user-selected file references. The offline player uses Media3, supports available embedded subtitles, speed controls, picture-in-picture on supported devices, resume and explicit background audio. File access depends on the Android document provider.
5. Reader view extracts plain text locally from eligible pages. Site scripts require an explicit choice on each HTTPS origin and do not run in private tabs. Scripts can access displayed content. Clear the script field or use **Site script permissions** to revoke a saved origin.
6. **Close all private tabs in this window** ends the private session in that window in one tap. For regular tabs, enable **Settings → Privacy protections → One-tap clearing** to add **Delete last 15 minutes now**. It deletes recent browsing history, site data and cache and closes eligible tabs immediately. Multiple windows or managed history restrictions bring up the normal review dialog. The separate **Delete browsing data** command still lets you review the time range. The shortcut defaults off and stays out of backups.

## Search engines

Google is the initial fallback. Use Settings → Search engine to switch providers or manage supported search shortcuts. Chromium’s regional selection and administrator policies still apply.

On a regular new tab, the row above frequent sites has four actions. Scroll the row horizontally if screen width or large fonts limit the space.

| Action | What happens |
|---|---|
| Microphone | Chromium requests microphone access as needed and starts voice recognition. A supported speech service must be installed. Check Android permissions if voice input is unavailable. |
| Google Lens | Choose a photo using the Android picker. Review it, then tap **Search** to submit it through Chromium. Cancel to discard it. Inzy accepts decodable images up to 20 MiB and 100 megapixels with neither dimension above 32,768 pixels. It converts them to JPEG with a maximum long edge of 1,600 pixels and omits the source filename and EXIF data. |
| AI Mode | Enter up to 2,048 characters and tap **Search** to ask Google Search in AI Mode. Google may return ordinary results where AI Mode is unavailable. |
| Gemini | Opens the Google Gemini web app. Start a chat there. Google may require sign-in. |

These Google web features need internet access. Availability depends on Google's services, account, region and device policies. Inzy embeds no Gemini API key. The shortcuts send no current tab contents or history. Questions submitted to Google Search can appear in local history.

## Import browser data

Choose **Settings → Import browser data**, pick a category and open a file you exported yourself. Extract any ZIP on your device first. The Android picker grants access to a single document. Review the counts before tapping **Import**. A summary reports entries accepted by Chromium and entries skipped. Storage writes can finish asynchronously. If import is interrupted, some accepted entries can remain.

| Category | Supported input | Destination and limits |
|---|---|---|
| Website accounts and passwords | Chrome or Google Password Manager, Edge, Brave and Firefox password CSV with URL, username and password columns | Inzy’s local password manager. Confirm your Android screen lock. Existing login conflicts and repeated origin/username pairs are skipped. Up to 5,000 unique logins. |
| Addresses and contacts | CSV with a name, street, city, region, postal code, country, email and phone as available. JSON arrays or supported Autofill Profile and addresses lists also work. | Local Autofill profiles. Provide a street, phone or email. Use a two-letter country code such as IN. Missing countries use the device region. Up to 2,000 entries. |
| Browsing and search history | Google Takeout Chrome BrowserHistory.json, Google Search MyActivity.json with titleUrl and time, or URL/title/time CSV | The latest eligible visit per URL in the file, within 90 days. Up to 25,000 unique links. Repeating an import can add visits. Search result URLs appear in history without running searches or sending terms to the search provider. |
| Bookmarks | Netscape bookmarks HTML exported by Chrome, Firefox, Brave or Edge, or URL/title CSV | Up to 10,000 web links in Mobile bookmarks. Folders, favicons, non-web schemes and bookmarklets are skipped. |

Use UTF-8 files up to 32 MiB. CSV accepts commas, semicolons or tabs. Split large exports into smaller files with the same headers. Timestamps can use ISO 8601, Unix seconds, milliseconds, microseconds or Chromium microseconds since 1601. Tracking parameters and fragments are removed from imported history and bookmark links. Recognized authentication and session URLs are skipped. Never share an export in a bug report.

**Getting the files.** In Chrome or Google Password Manager use the password export action in password manager settings. For bookmarks, desktop browsers usually offer an HTML export in their bookmark manager. Google Takeout can supply browsing or search history when it exists in the account. Availability varies by browser, profile, platform and policy. Address CSV can also be prepared locally with the first row `full_name,street_address,city,state,postal_code,country_code,phone,email`.

**Accounts.** Imported logins pair website usernames with passwords. Android isolates other apps’ profiles. Google sign-in, Chrome sync, active sessions, cookies, passkeys, payment methods and verification codes are excluded. The optional Google account action opens the Google website in Inzy for a new sign-in. Delete plaintext exports after verifying the result, including copies in cloud storage or trash where applicable.

## Default browser

Select **Settings → Make Inzy default browser**. On Android 10 or later, Inzy requests the browser role. Older versions or devices without the chooser use Android’s default apps settings. The system requires your selection. Returning to Inzy refreshes the displayed status. A managed device may restrict changing default apps. Changing the default browser leaves the selected search provider unchanged.

When Android identifies another default browser, Inzy can also show **Make Inzy your default browser?** after 30 minutes of cumulative active use. Counting starts with interaction in a focused regular tab and stops after one minute without input, on tab hide, on window blur or when leaving the app. The reminder waits for a short break in input and avoids full-screen viewing, text editing and other dialogs. No automatic prompt appears for an unassigned browser role, unknown handler or private tab.

**Set as default** opens Android’s chooser. **Not now**, dismissing the dialog or cancelling the chooser snoozes reminders for seven days. Another 30 active minutes are required after the snooze. **Don’t ask again** disables automatic reminders. The manual Settings action remains available.

## Passwords and optional services

Android Autofill is enabled in the upstream configuration. Under **Autofill and passwords**, use **Passwords and autofill providers** for Android’s selector or **Autofill with Google** for the Google provider request. Some systems offer only general security settings. Provider availability and filling web fields depend on Android, the installed service and its browser support. Selecting a service can affect other apps.

Google Password Manager opens a fixed HTTPS web address in the browser. Use Google’s own sign-in page if desired. There is no Inzy access to a Google account vault or Chrome sync API. The separate local password manager is retained. The separate three-dot menu entry for Gemini starts disabled. Settings → Gemini shortcut adds or removes that menu entry independently of the regular new-tab button. It does not include page text, URL or a prefilled question.

## Portable data

From regular browsing, choose **Privacy and page tools → Encrypted backup and restore**. Choose a document provider and use a unique passphrase of at least ten characters. The INZ1 format uses PBKDF2-HMAC-SHA256 with 600,000 rounds, a random 16-byte salt and AES-256-GCM with a 12-byte nonce. Export and restore reject recognized authentication and session parameters. Avoid saving links that contain personal information. Restore merges supported playlist links and applies the four protection switches. Keep the passphrase separately. There is no recovery service. Review the [privacy notice](../PRIVACY.md) for exclusions.
