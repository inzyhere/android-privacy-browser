package org.chromium.chrome.browser.inzy;

import java.net.URI;
import java.net.URLDecoder;
import java.util.Locale;
import java.util.regex.Pattern;

/** Browser-initiated top-level GETs only. Never reserialize query values. */
public final class Navigation {
    private static final Pattern TRACKING = Pattern.compile(
            "utm_(source|medium|campaign|term|content|id)|fbclid|gclid|yclid|mc_eid");
    private static final Pattern PROTECTED = Pattern.compile(
            "x-amz-.*|x-goog-.*|sig|signature|policy|token|access_token|hdnea|key-pair-id|"
            + "oauth_.*|code|state|samlrequest|samlresponse|hmac|auth|expires|jwt|sid|session.*|jsessionid|.*_token|api_key|apikey|authkey");

    private Navigation() {}

    public static String clean(String url) {
        try {
            if (url == null || url.length() > 32768 || url.indexOf('?') < 0) return url;
            URI uri = URI.create(url);
            String query = uri.getRawQuery();
            if (query == null || query.length() > 16384 || uri.getHost() == null
                    || uri.getRawUserInfo() != null || !("https".equalsIgnoreCase(uri.getScheme())
                    || "http".equalsIgnoreCase(uri.getScheme()))) return url;
            StringBuilder kept = new StringBuilder();
            int count = 0;
            for (String field : query.split("&", -1)) {
                int eq = field.indexOf('=');
                String key = URLDecoder.decode(eq < 0 ? field : field.substring(0, eq), "UTF-8")
                        .toLowerCase(Locale.ROOT);
                if (PROTECTED.matcher(key).matches()) return url;
                if (!TRACKING.matcher(key).matches()) {
                    if (count++ > 0) kept.append('&');
                    kept.append(field);
                }
            }
            if (kept.length() == query.length()) return url;
            int start = url.indexOf('?');
            return url.substring(0, start) + (count == 0 ? "" : "?" + kept)
                    + url.substring(start + query.length() + 1);
        } catch (IllegalArgumentException | java.io.UnsupportedEncodingException badUrl) {
            return url;
        }
    }

    /** Persist origins, never credentials or media query tokens. */
    public static String origin(String url) {
        try {
            URI uri = URI.create(url);
            if (uri.getHost() == null || uri.getRawUserInfo() != null
                    || !"https".equalsIgnoreCase(uri.getScheme()) || uri.getPort() > 65535) return "";
            return "https://" + uri.getHost().toLowerCase(Locale.ROOT)
                    + (uri.getPort() < 0 || uri.getPort() == 443 ? "" : ":" + uri.getPort());
        } catch (IllegalArgumentException e) {
            return "";
        }
    }

    static String pageLink(String url) {
        if (url.length() > 8192 || origin(url).isEmpty()) return "";
        String clean = clean(url);
        URI link = URI.create(clean);
        // Reject session IDs carried as path parameters as well as query parameters.
        String path = link.getPath().toLowerCase(Locale.ROOT);
        if (path.contains(";jsessionid=") || path.contains(";sessionid=")
                || path.contains(";sid=")) return "";
        String query = link.getRawQuery();
        if (query != null) {
            for (String field : query.split("&")) {
                String key = field.split("=", 2)[0].toLowerCase(Locale.ROOT);
                if (key.contains("%") || PROTECTED.matcher(key).matches()) return "";
            }
        }
        return clean.split("#", 2)[0];
    }
}
