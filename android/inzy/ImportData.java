package org.chromium.chrome.browser.inzy;

import android.util.JsonReader;
import android.util.JsonToken;

import java.io.BufferedReader;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Reads a single user-selected export. No file, network or profile writes. */
public final class ImportData {
    public enum Kind {
        LOGINS("Website accounts and passwords", 5000),
        ADDRESSES("Addresses and contacts", 2000),
        HISTORY("Browsing and search history", 25000),
        BOOKMARKS("Bookmarks", 10000);

        public final String label;
        final int limit;
        Kind(String label, int limit) {
            this.label = label;
            this.limit = limit;
        }
    }

    public static final class Row {
        public String url = "", title = "", username = "", password = "";
        public String fullName = "", company = "", street = "", city = "", region = "";
        public String postcode = "", country = "", phone = "", email = "";
        public long time;
        public int visits = 1;

        public String addressKey() {
            return String.join("\u0000", fullName, company, street, city, region,
                    postcode, country, phone, email).toLowerCase(Locale.ROOT);
        }
    }

    private static final int MAX_BYTES = 32 * 1024 * 1024;
    private static final int MAX_FIELD = 16384;
    private static final int MAX_COLUMNS = 128;
    private static final long MAX_AGE = 90L * 86400000;
    private static final Set<String> COUNTRIES = new HashSet<>(Arrays.asList(Locale.getISOCountries()));
    private static final Pattern ANCHOR = Pattern.compile(
            "(?i)<a\\s+([^>]{1,32768})>([^<]{0,8192})</a\\s*>");
    private static final Pattern HREF = Pattern.compile(
            "(?i)(?:^|\\s)href\\s*=\\s*(?:\"([^\"]+)\"|'([^']+)')");
    private static final Pattern ENTITY = Pattern.compile(
            "&(amp|quot|apos|lt|gt|#\\d{1,7}|#x[0-9a-fA-F]{1,6});");
    public final Kind kind;
    public final List<Row> rows = new ArrayList<>();
    public int skipped;
    public int expired;
    private final long now;
    private final Map<String, Row> unique = new HashMap<>();
    private long storedChars;

    private ImportData(Kind kind, long now) {
        this.kind = kind;
        this.now = now;
    }

    public void clear() {
        for (Row row : rows) row.password = "";
        rows.clear();
        unique.clear();
    }

    private static void require(boolean ok) throws IOException {
        if (!ok) throw new IOException("Invalid or oversized export");
    }

    private static final class LimitedInput extends FilterInputStream {
        int remaining = MAX_BYTES;
        LimitedInput(InputStream source) { super(source); }

        @Override public int read() throws IOException {
            int b = super.read();
            if (b >= 0) require(--remaining >= 0);
            return b;
        }

        @Override public int read(byte[] buf, int off, int size) throws IOException {
            int count = super.read(buf, off, Math.min(size, remaining + 1));
            if (count > 0) {
                remaining -= count;
                require(remaining >= 0);
            }
            return count;
        }
    }

    public static ImportData read(Kind kind, InputStream source, long now) throws IOException {
        require(source != null);
        ImportData result = new ImportData(kind, now);
        try (BufferedReader input = new BufferedReader(new InputStreamReader(
                new LimitedInput(source), StandardCharsets.UTF_8.newDecoder()))) {
            input.mark(1);
            if (input.read() != '\ufeff') input.reset();
            int first;
            do {
                input.mark(1);
                first = input.read();
            } while (first >= 0 && Character.isWhitespace(first));
            require(first != -1);
            input.reset();
            if (first == '<' && kind == Kind.BOOKMARKS) result.bookmarks(input);
            else if (first == '[' || first == '{') {
                require(kind == Kind.HISTORY || kind == Kind.ADDRESSES);
                result.json(new JsonReader(input));
            } else result.csv(input);
            result.unique.clear();
            return result;
        } catch (IOException | RuntimeException failed) {
            result.clear();
            // Don't propagate file contents in parser errors.
            throw new IOException("Unreadable export");
        }
    }

    // CSV records can contain embedded commas, escaped quotes and line breaks.
    private void csv(BufferedReader in) throws IOException {
        List<String> fields = new ArrayList<>(), header = new ArrayList<>();
        StringBuilder value = new StringBuilder();
        boolean quoted = false, closed = false;
        int delimiter = 0;
        while (true) {
            if (Thread.currentThread().isInterrupted()) throw new IOException();
            int c = in.read();
            if (quoted) {
                require(c != -1);
                if (c == '"') {
                    in.mark(1);
                    if (in.read() == '"') value.append('"');
                    else {
                        in.reset();
                        quoted = false;
                        closed = true;
                    }
                } else value.append((char)c);
            } else if (c == '"' && value.length() == 0 && !closed) {
                quoted = true;
            } else {
                if (delimiter == 0 && (c == ',' || c == ';' || c == '\t')) delimiter = c;
                if (c == -1 || c == '\r' || c == '\n' || (delimiter != 0 && c == delimiter)) {
                    if (c == '\r') {
                        in.mark(1);
                        if (in.read() != '\n') in.reset();
                    }
                    fields.add(value.toString());
                    require(fields.size() <= MAX_COLUMNS);
                    value.setLength(0);
                    closed = false;
                    if (c == delimiter && delimiter != 0) continue;
                    if (fields.size() > 1 || !fields.get(0).isEmpty()) {
                        if (header.isEmpty()) {
                            for (String h : fields) {
                                String k = key(h);
                                require(k.isEmpty() || !header.contains(k));
                                header.add(k);
                            }
                            boolean secrets = header.contains("password") || header.contains("loginpassword");
                            require(secrets == (kind == Kind.LOGINS));
                        } else if (fields.size() == header.size()) {
                            Map<String, String> map = new HashMap<>();
                            for (int i = 0; i < fields.size(); ++i) map.put(header.get(i), fields.get(i));
                            accept(map);
                        } else skipped++;
                    }
                    fields.clear();
                    if (c == -1) break;
                } else {
                    require(c != '"' && !closed && c != 0);
                    value.append((char)c);
                }
            }
            require(value.length() <= MAX_FIELD);
        }
    }

    private void json(JsonReader input) throws IOException {
        if (input.peek() == JsonToken.BEGIN_ARRAY) jsonRows(input);
        else {
            input.beginObject();
            while (input.hasNext()) {
                String name = key(input.nextName());
                boolean wanted = kind == Kind.HISTORY
                        ? name.equals("browserhistory") || name.equals("history") || name.equals("visits")
                        : name.equals("autofillprofile") || name.equals("autofillprofiles")
                            || name.equals("addresses") || name.equals("addressesandmore");
                if (wanted && input.peek() == JsonToken.BEGIN_ARRAY) jsonRows(input);
                else input.skipValue();
            }
            input.endObject();
        }
        require(input.peek() == JsonToken.END_DOCUMENT);
    }

    private void jsonRows(JsonReader input) throws IOException {
        input.beginArray();
        while (input.hasNext()) {
            if (Thread.currentThread().isInterrupted()) throw new IOException();
            Map<String, String> row = new HashMap<>();
            input.beginObject();
            while (input.hasNext()) {
                String k = key(input.nextName());
                boolean array = input.peek() == JsonToken.BEGIN_ARRAY;
                if (array) input.beginArray();
                if (input.peek() == JsonToken.STRING || input.peek() == JsonToken.NUMBER) {
                    String value = input.nextString();
                    require(value.length() <= MAX_FIELD && row.size() < MAX_COLUMNS);
                    require(!row.containsKey(k));
                    row.put(k, value);
                } else if (!array) input.skipValue();
                if (array) {
                    while (input.hasNext()) input.skipValue();
                    input.endArray();
                }
            }
            input.endObject();
            accept(row);
        }
        input.endArray();
    }

    private static String entityText(String text) {
        Matcher matcher = ENTITY.matcher(text);
        StringBuilder out = new StringBuilder();
        int start = 0;
        while (matcher.find()) {
            out.append(text, start, matcher.start());
            String name = matcher.group(1);
            switch (name) {
                case "amp": out.append('&'); break;
                case "quot": out.append('"'); break;
                case "apos": out.append('\''); break;
                case "lt": out.append('<'); break;
                case "gt": out.append('>'); break;
                default:
                    int code = name.startsWith("#x") ? Integer.parseInt(name.substring(2), 16)
                            : Integer.parseInt(name.substring(1));
                    if (Character.isValidCodePoint(code)) out.appendCodePoint(code);
            }
            start = matcher.end();
        }
        return out.append(text.substring(start)).toString();
    }

    private void bookmarks(BufferedReader input) throws IOException {
        // Netscape bookmark exports write one anchor per line. Ignore icon data and scripts.
        StringBuilder line = new StringBuilder();
        for (int c; ; ) {
            if (Thread.currentThread().isInterrupted()) throw new IOException();
            c = input.read();
            if (c != '\n' && c != -1) {
                if (line.length() <= 32768) line.append((char)c);
                continue;
            }
            if (line.length() > 32768) skipped++;
            else {
                Matcher anchor = ANCHOR.matcher(line);
                while (anchor.find()) {
                    Matcher url = HREF.matcher(anchor.group(1));
                    if (!url.find()) { skipped++; continue; }
                    String address = url.group(1) != null ? url.group(1) : url.group(2);
                    Map<String, String> row = new HashMap<>();
                    row.put("url", entityText(address));
                    row.put("title", entityText(anchor.group(2)));
                    accept(row);
                }
            }
            line.setLength(0);
            if (c == -1) break;
        }
    }

    private static String key(String name) {
        return name.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]", "");
    }

    private static String get(Map<String, String> fields, String... keys) {
        for (String k : keys) {
            String value = fields.get(k);
            if (value != null && !value.isEmpty()) return value;
        }
        return "";
    }

    private static String site(String raw, boolean login) {
        if (raw.length() > 8192 || raw.indexOf('\\') >= 0) return "";
        try {
            URI uri = URI.create(raw.trim());
            String scheme = uri.getScheme();
            if (!("https".equalsIgnoreCase(scheme) || "http".equalsIgnoreCase(scheme))
                    || uri.getRawUserInfo() != null || uri.getHost() == null
                    || uri.getPort() == 0 || uri.getPort() > 65535) return "";
            if (login) {
                boolean secure = scheme.equalsIgnoreCase("https");
                int port = uri.getPort();
                return (secure ? "https://" : "http://") + uri.getHost().toLowerCase(Locale.ROOT)
                        + (port == -1 || port == (secure ? 443 : 80) ? "" : ":" + port) + "/";
            }
            // Strip fragments and reject recognisable access, session and authentication URLs.
            String clear = Navigation.pageLink("https" + raw.trim().substring(scheme.length()));
            return clear.isEmpty() ? "" : scheme.toLowerCase(Locale.ROOT) + clear.substring(5);
        } catch (IllegalArgumentException bad) {
            return "";
        }
    }

    private static long time(String input) {
        if (input.isEmpty()) return 0;
        try {
            if (!input.matches("[0-9]{9,17}")) return Instant.parse(input).toEpochMilli();
            long value = Long.parseLong(input);
            if (value >= 10000000000000000L) return value / 1000 - 11644473600000L;
            if (value >= 100000000000000L) return value / 1000;
            return value < 100000000000L ? value * 1000 : value;
        } catch (RuntimeException invalid) {
            return 0;
        }
    }

    private void accept(Map<String, String> fields) throws IOException {
        Row r = new Row();
        for (String field : fields.values()) {
            if (field.indexOf('\0') >= 0) { skipped++; return; }
        }
        String id;
        if (kind == Kind.ADDRESSES) {
            r.fullName = get(fields, "namefull", "fullname", "name").trim();
            if (r.fullName.isEmpty()) r.fullName = (get(fields, "firstname", "givenname", "namefirst")
                    + " " + get(fields, "lastname", "familyname", "namelast")).trim();
            r.company = get(fields, "companyname", "company", "organization", "organization1name").trim();
            r.street = get(fields, "streetaddress", "addresshomestreetaddress", "street", "address",
                    "address1street", "addressline1", "addresshomeline1").trim();
            String second = get(fields, "addressline2", "addresshomeline2").trim();
            if (!second.isEmpty()) r.street = (r.street + "\n" + second).trim();
            r.city = get(fields, "city", "locality", "addresshomecity", "address1city", "addresslevel2").trim();
            r.region = get(fields, "region", "state", "addresshomestate", "address1region", "addresslevel1").trim();
            r.postcode = get(fields, "postalcode", "zip", "zipcode", "addresshomezip", "address1postalcode").trim();
            r.phone = get(fields, "phone", "tel", "phonenumber", "phonehomewholenumber", "phone1value").trim();
            r.email = get(fields, "email", "emailaddress", "email1value").trim();
            r.country = get(fields, "countrycode", "addresshomecountry", "country", "address1country").trim()
                    .toUpperCase(Locale.ROOT);
            if (!r.country.isEmpty() && !COUNTRIES.contains(r.country)) {
                for (String code : COUNTRIES) {
                    if (new Locale("", code).getDisplayCountry(Locale.ENGLISH).equalsIgnoreCase(r.country)) {
                        r.country = code;
                        break;
                    }
                }
                if (!COUNTRIES.contains(r.country)) { skipped++; return; }
            }
            if (r.country.isEmpty()) r.country = Locale.getDefault().getCountry();
            if (!COUNTRIES.contains(r.country) || (r.street.isEmpty() && r.phone.isEmpty() && r.email.isEmpty())
                    || r.addressKey().length() > 4096) { skipped++; return; }
            id = r.addressKey();
        } else {
            r.url = site(get(fields, "url", "origin", "website", "loginuri", "titleurl", "uri", "hostname"),
                    kind == Kind.LOGINS);
            if (r.url.isEmpty()) { skipped++; return; }
            id = r.url;
            if (kind == Kind.LOGINS) {
                r.username = get(fields, "username", "loginusername", "email", "user", "login");
                r.password = get(fields, "password", "loginpassword");
                if (r.username.length() > 1024 || r.password.isEmpty() || r.password.length() > 4096
                        || fields.keySet().stream().noneMatch(k -> k.equals("username")
                            || k.equals("loginusername") || k.equals("email") || k.equals("user")
                            || k.equals("login"))) { skipped++; return; }
                id += "\u0000" + r.username;
            } else {
                r.title = get(fields, "title", "name", "pagetitle").trim();
                if (r.title.isEmpty()) r.title = URI.create(r.url).getHost();
                if (r.title.length() > 1024) r.title = r.title.substring(0, 1024);
                if (kind == Kind.HISTORY) {
                    r.time = time(get(fields, "timeusec", "time", "timestamp", "lastvisittime",
                            "lastvisitdate", "visittime", "lastvisit", "date"));
                    if (r.time <= 0 || r.time > now) { skipped++; return; }
                    if (r.time < now - MAX_AGE) { expired++; return; }
                    String count = get(fields, "visitcount", "visits");
                    if (count.matches("[0-9]{1,6}")) r.visits = Math.max(1, Integer.parseInt(count));
                }
            }
        }
        Row existing = unique.get(id);
        if (existing != null) {
            if (kind == Kind.HISTORY && r.time > existing.time) {
                existing.time = r.time;
                existing.title = r.title;
            }
            skipped++;
            return;
        }
        storedChars += id.length() + r.title.length() + r.password.length();
        require(rows.size() < kind.limit && storedChars <= 8000000);
        rows.add(r);
        unique.put(id, r);
    }
}
