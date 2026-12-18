# Inzy privacy notice for development builds

This notice describes the source configuration. A network audit of a complete Android build is still required.

## On the device

Chromium stores normal browsing history, site data, permissions, bookmarks, downloads, tabs and local passwords in its profile. New-tab shortcuts use local history. Use **Delete browsing data** to review and clear Chromium data. The optional regular-tab shortcut deletes the last 15 minutes without another prompt where policy and window state allow. Recent site data deletion may sign you out. Private browsing uses an off-the-record profile. Closing private tabs cannot erase files you saved, activity a website observed or records kept by a network provider.

Inzy keeps protection choices, optional site scripts, playlist titles and links, document references, media positions and optional shortcut preferences in app storage. Delete playlist entries from Playlists and revoke scripts under **Site script permissions**. These items are separate from Chromium’s browsing-data dialog. Clearing app storage removes local settings and can destroy local passwords. Delete exports and downloaded documents separately through the document provider.

The default-browser reminder checks Android’s browser role and resolves a generic HTTPS link locally. No request goes to the example address. Inzy stores an aggregate active-time counter, the earliest next reminder date or your opt-out in app preferences. It ignores private tabs and background time. This feature records no pages, text or interaction history and requests no access to other apps’ usage statistics. The counter and reminder choices stay out of manual backups.

## Importing from another browser

Inzy reads a document you select through Android. Parsing happens on-device and the review shows counts only. Inzy does not upload the file, log its contents, or retain a file-access grant for import. The document provider may download a cloud file in response to your choice. A password CSV contains readable secrets even after the import. Delete it securely after verifying your logins.

Import writes to Chromium’s regular local profile. Device authentication is required before importing saved logins. Inzy does not read another app’s private storage or transfer its session cookies, passkeys or sign-in state. Selecting Google web sign-in contacts Google. History links may contain personal search terms and appear in normal browsing history and local suggestions. Remove them through **Delete browsing data**. Delete imported addresses, bookmarks or passwords in their own managers. Inzy’s encrypted playlist backup does not include these imported stores.

## Connections

- Google is the initial search provider. Submitted searches go to your selected provider. Change it under Settings → Search engine. Browser search suggestions remain off by default.
- On regular new tabs, tapping the microphone starts Chromium’s voice search. Android or the installed speech service may process audio online. The resulting search uses the configured provider.
- Google Lens receives a resized, re-encoded copy of a photo only after you confirm the preview. The image itself can contain sensitive information. The Android picker or a cloud document provider may contact its service to retrieve the file. Inzy requests no persistent photo access.
- AI Mode includes your submitted question in a Google Search URL. Gemini opens its web app without passing a question or page content. These explicit Google actions work independently of your search provider. Normal website cookies, history and any Google account activity settings apply. Loading the action row alone initiates no Google search or upload.
- Sites, search providers and extensions receive requests you make. Review permissions before installing extensions. Private access should remain off unless specifically needed.
- Network rules and the optional cosmetic classifier are generated at build time. The project has no profile server, advertising SDK or cloud classifier. Metrics reporting, browser account sign-in, prefetch preferences and search suggestions are restricted through upstream patches. Chromium, Android, extensions and document providers may make independent network requests.
- Opening a media source can contact its host to fetch a playlist or size. Saving sends requests for the selected file or segments. The downloader does not copy browser cookies. Media URLs may themselves include tokens. Notification text and downloaded files can be visible outside the app.
- Optional Google Password Manager and Gemini shortcuts make normal web requests to Google when selected. A chosen Android autofill service may process form details under that provider’s terms. Browser sync with Google is unavailable. No Inzy service handles Google credentials.
- **Help and feedback** opens a local dialog. Sharing starts Android’s chooser with a blank report template. Review the destination and remove personal data. Developer tools, traces and user scripts can expose page content. Enable them only for trusted work.

## Backups

Android app backup is disabled in the patched manifest. Manual encrypted exports contain protection switches and playlist page links with titles and group names. They exclude credentials, cookies, bookmarks, history, scripts, files, file references, developer options and the Gemini preference. Your selected storage provider can retain or synchronize exported documents. There is no Inzy backup server. See the [format and recovery notes](docs/features.md).

Please follow [security reporting](SECURITY.md) for suspected privacy defects.
