package org.chromium.chrome.browser.inzy;

import static org.chromium.chrome.browser.inzy.FeatureTest.require;
import static org.chromium.chrome.browser.inzy.ImportData.Kind.*;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Locale;

public final class ImportTest {
    static final long NOW = Instant.parse("2026-05-01T00:00:00Z").toEpochMilli();

    static ImportData parse(ImportData.Kind kind, String data) throws IOException {
        return ImportData.read(kind, new ByteArrayInputStream(data.getBytes(StandardCharsets.UTF_8)), NOW);
    }

    static void reject(ImportData.Kind kind, String text) throws Exception {
        try {
            parse(kind, text);
            throw new AssertionError("Invalid file accepted");
        } catch (IOException expected) {
            require(!expected.getMessage().contains("sample-secret"));
        }
    }

    public static void main(String[] args) throws Exception {
        Locale.setDefault(Locale.US);
        ImportData login = parse(LOGINS, "\ufeffname,url,username,password,note\r\n"
                + "Example,https://Example.org:443/path?token=foo,alex,\" sample,\"\"secret\"\"\n \",\r\n"
                + "Example,https://example.org,alex,changed,\r\n"
                + "Bad,https://other@host.example/,alex,x,\r\n"
                + "Bad,javascript:alert(1),alex,x,\r\n"
                + "Blank,https://blank.example/,,,");
        require(login.rows.size() == 1 && login.skipped == 4);
        ImportData.Row account = login.rows.get(0);
        require(account.url.equals("https://example.org/"));
        require(account.username.equals("alex") && account.password.equals(" sample,\"secret\"\n "));
        login.clear();
        require(login.rows.isEmpty() && account.password.isEmpty());
        ImportData firefox = parse(LOGINS, "\"url\",\"username\",\"password\",\"httpRealm\"\n"
                + "\"https://example.com\",\"\",\"example123\",\"\"");
        require(firefox.rows.size() == 1 && firefox.rows.get(0).username.isEmpty());
        require(parse(LOGINS, "URL;Username;Password\nhttps://example.org;test; x ").rows
                .get(0).password.equals(" x "));
        reject(LOGINS, "url,username,password\nhttps://example.org,a,\"sample-secret");
        reject(LOGINS, "url,username,password,password\nhttps://example.org,a,b,c");
        reject(HISTORY, "url,username,password\nhttps://example.org,u,sample-secret");
        reject(LOGINS, "url,username,password\nhttps://example.org,u," + "a".repeat(16385));
        ImportData addresses = parse(ADDRESSES,
                "First Name,Last Name,Address 1 - Street,Address 1 - City,Address 1 - Country,"
                + "Address 1 - Postal Code,E-mail 1 - Value,Phone 1 - Value\n"
                + "Test,Person,\"Flat 5, Sample St\",Delhi,India,012345,t@example.org,+919999999999\n");
        require(addresses.rows.size() == 1);
        ImportData.Row address = addresses.rows.get(0);
        require(address.country.equals("IN") && address.postcode.equals("012345"));
        require(address.fullName.equals("Test Person") && address.street.equals("Flat 5, Sample St"));
        ImportData profile = parse(ADDRESSES, "{\"Autofill Profile\":[{\"name_full\":[\"Example\"],"
                + "\"address_home_street_address\":\"Somewhere\",\"address_home_country\":\"IN\"}]}");
        require(profile.rows.get(0).fullName.equals("Example"));
        String history = "{\"Browser History\":[{\"url\":\"https://example.org/?q=coffee&utm_source=x\","
                + "\"title\":\"Coffee\",\"time_usec\":" + (NOW - 60000) * 1000 + "},"
                + "{\"url\":\"https://example.org/?q=coffee\",\"time_usec\":" + (NOW - 1000) * 1000 + "},"
                + "{\"url\":\"https://example.org/?token=unsafe\",\"time_usec\":" + NOW * 1000 + "},"
                + "{\"url\":\"https://expired.example/\",\"time_usec\":1581000000000000}]}";
        ImportData visits = parse(HISTORY, history);
        require(visits.rows.size() == 1 && visits.expired == 1 && visits.skipped == 2);
        require(visits.rows.get(0).url.equals("https://example.org/?q=coffee"));
        require(visits.rows.get(0).time == NOW - 1000);
        require(parse(HISTORY, "[{\"titleUrl\":\"https://www.google.com/search?q=tea\","
                + "\"time\":\"2026-04-30T22:00:00Z\",\"products\":[\"Search\"]}]").rows.size() == 1);
        require(parse(HISTORY, "url,title,last_visit_time\nhttp://example.test/,Page,"
                + (NOW + 11644473600000L) * 1000).rows.size() == 1);
        reject(HISTORY, "{\"Browser History\":[{\"title\":\"test\"");
        ImportData links = parse(BOOKMARKS, "<!DOCTYPE NETSCAPE-Bookmark-file-1>\n"
                + "<DT><A HREF=\"https://example.org/?a=1&amp;b=2\" ADD_DATE=\"1\">A &amp; B</A>\n"
                + "<DT><A HREF=\"javascript:alert(1)\">Skip</A>\n"
                + "<a href='file:///private'>Skip</a>");
        require(links.rows.size() == 1 && links.skipped == 2);
        require(links.rows.get(0).title.equals("A & B"));
        require(links.rows.get(0).url.equals("https://example.org/?a=1&b=2"));
        System.out.println("Passed login CSV, addresses, Takeout, Google Search, bookmark and rejection checks");
    }
}
