package org.chromium.chrome.browser.inzy;

import org.chromium.chrome.browser.autofill.PersonalDataManager;
import org.chromium.chrome.browser.autofill.PersonalDataManagerFactory;
import org.chromium.chrome.browser.bookmarks.BookmarkModel;
import org.chromium.chrome.browser.history.BrowsingHistoryBridge;
import org.chromium.chrome.browser.password_manager.PasswordStoreBridge;
import org.chromium.chrome.browser.password_manager.PasswordStoreCredential;
import org.chromium.chrome.browser.preferences.Pref;
import org.chromium.chrome.browser.profiles.Profile;
import org.chromium.components.autofill.AutofillProfile;
import org.chromium.components.autofill.FieldType;
import org.chromium.components.bookmarks.BookmarkId;
import org.chromium.components.user_prefs.UserPrefs;
import org.chromium.url.GURL;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** UI-thread adapter for a single import into the active, regular Chromium profile. */
public final class ImportTarget implements ImportFlow.Target {
    private final Profile profile;
    private PasswordStoreBridge passwords;
    private PersonalDataManager addresses;
    private BookmarkModel bookmarks;
    private final Set<String> known = new HashSet<>();
    private boolean indexed;

    public ImportTarget(Profile profile) { this.profile = profile; }

    @Override public boolean available() {
        return profile.isNativeInitialized() && !profile.isOffTheRecord();
    }

    private boolean savingEnabled() {
        return UserPrefs.get(profile).getBoolean(Pref.CREDENTIALS_ENABLE_SERVICE);
    }

    @Override public boolean ready(ImportData.Kind kind) {
        if (!available()) return false;
        switch (kind) {
            case LOGINS:
                if (!savingEnabled()) return false;
                if (passwords == null) passwords = new PasswordStoreBridge(profile);
                return passwords.localImportReady();
            case ADDRESSES:
                if (addresses == null) addresses = PersonalDataManagerFactory.getForProfile(profile);
                if (!addresses.isAutofillProfileEnabled()) return false;
                PersonalDataManager.PersonalDataManagerObserver observer = () -> {};
                boolean loaded = addresses.registerDataObserver(observer);
                addresses.unregisterDataObserver(observer);
                if (loaded && !indexed) {
                    for (AutofillProfile item : addresses.getProfilesForSettings()) {
                        ImportData.Row row = new ImportData.Row();
                        row.fullName = item.getInfo(FieldType.NAME_FULL);
                        row.company = item.getInfo(FieldType.COMPANY_NAME);
                        row.street = item.getInfo(FieldType.ADDRESS_HOME_STREET_ADDRESS);
                        row.city = item.getInfo(FieldType.ADDRESS_HOME_CITY);
                        row.region = item.getInfo(FieldType.ADDRESS_HOME_STATE);
                        row.postcode = item.getInfo(FieldType.ADDRESS_HOME_ZIP);
                        row.country = item.getInfo(FieldType.ADDRESS_HOME_COUNTRY);
                        row.phone = item.getInfo(FieldType.PHONE_HOME_WHOLE_NUMBER);
                        row.email = item.getInfo(FieldType.EMAIL_ADDRESS);
                        known.add(row.addressKey());
                    }
                    indexed = true;
                }
                return loaded;
            case BOOKMARKS:
                if (bookmarks == null) bookmarks = BookmarkModel.getForProfile(profile);
                return bookmarks.isBookmarkModelLoaded() && bookmarks.isEditBookmarksEnabled();
            default:
                return true;
        }
    }

    @Override public int write(ImportData.Kind kind, List<ImportData.Row> rows) {
        if (!available()) return 0;
        if (kind == ImportData.Kind.HISTORY) {
            List<String> urls = new ArrayList<>(), titles = new ArrayList<>();
            long[] times = new long[rows.size()];
            for (int i = 0; i < rows.size(); i++) {
                ImportData.Row row = rows.get(i);
                urls.add(row.url);
                titles.add(row.title);
                times[i] = row.time;
            }
            return BrowsingHistoryBridge.importVisits(profile, urls, titles, times);
        }
        int accepted = 0;
        for (ImportData.Row row : rows) {
            switch (kind) {
                case LOGINS:
                    GURL site = new GURL(row.url);
                    if (site.isValid() && savingEnabled()
                            && known.add(site.getSpec() + "\u0000" + row.username)
                            && passwords.importIntoLocalProfile(
                                    new PasswordStoreCredential(site, row.username, row.password))) {
                        accepted++;
                    }
                    row.password = "";
                    break;
                case ADDRESSES:
                    if (!addresses.isAutofillProfileEnabled() || !known.add(row.addressKey())) break;
                    AutofillProfile address = AutofillProfile.builder()
                            .setFullName(row.fullName).setCompanyName(row.company)
                            .setStreetAddress(row.street).setLocality(row.city)
                            .setRegion(row.region).setPostalCode(row.postcode)
                            .setCountryCode(row.country).setPhoneNumber(row.phone)
                            .setEmailAddress(row.email).build();
                    if (!addresses.setProfileToLocal(address).isEmpty()) accepted++;
                    break;
                case BOOKMARKS:
                    GURL url = new GURL(row.url);
                    BookmarkId parent = bookmarks.getMobileFolderId();
                    if (parent != null && url.isValid() && bookmarks.isEditBookmarksEnabled()
                            && !bookmarks.isBookmarked(url)
                            && bookmarks.addBookmark(parent, bookmarks.getChildCount(parent),
                                    row.title, url) != null) accepted++;
                    break;
                default: break;
            }
        }
        return accepted;
    }

    @Override public void close() {
        if (passwords != null) passwords.destroy();
        passwords = null;
        known.clear();
        indexed = false;
    }
}
