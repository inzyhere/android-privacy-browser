package org.chromium.chrome.browser.inzy;

import java.io.IOException;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Bounded HLS VOD subset. Reject unsupported playlists before requesting any fragments. */
final class Hls {
    static final class Unsupported extends IOException {
        private static final long serialVersionUID = 1L;
        Unsupported(String explanation) { super(explanation); }
    }

    static final int MAX_BYTES = 1024 * 1024;
    private static final Pattern ATTRIBUTE = Pattern.compile(
            "(?:^|,)([A-Z0-9-]+)=(\"[^\"]*\"|[^,]*)");
    final List<Variant> variants = new ArrayList<>();
    final List<URI> segments = new ArrayList<>();
    URI init;
    double seconds;

    static final class Variant {
        final URI url;
        final String label;
        final long bitsPerSecond;
        Variant(URI url, String attrs) throws IOException {
            this.url = url;
            if (!attr(attrs, "AUDIO").isEmpty()) throw new Unsupported("Separate audio renditions cannot be combined with this video.");
            String size = attr(attrs, "RESOLUTION");
            String rate = attr(attrs, "BANDWIDTH");
            String quality = size.matches("[0-9]{1,5}x[0-9]{1,5}")
                    ? size.substring(size.indexOf('x') + 1) + "p" : "Stream";
            bitsPerSecond = rate.matches("[0-9]{1,10}") ? Long.parseLong(rate) : 0;
            label = bitsPerSecond > 0 ? quality + " · " + bitsPerSecond / 1000 + " kb/s" : quality;
        }
    }

    private static String attr(String attrs, String key) {
        Matcher m = ATTRIBUTE.matcher(attrs);
        while (m.find()) {
            if (m.group(1).equals(key)) return m.group(2).replace("\"", "");
        }
        return "";
    }

    static URI resolve(URI base, String path) throws IOException {
        try {
            URI uri = base.resolve(path);
            if (!Navigation.origin(uri.toString()).isEmpty() && uri.getFragment() == null
                    && uri.toString().length() <= 8192) return uri;
        } catch (IllegalArgumentException ignored) {
            // Never send URLs with credentials, unsupported schemes or invalid escaping.
        }
        throw new IOException("Invalid media address");
    }

    static Hls parse(URI base, String data) throws IOException {
        if (data.length() > MAX_BYTES) throw new IOException("Playlist too large");
        String[] lines = data.split("\\r?\\n");
        if (lines.length == 0 || !lines[0].trim().equals("#EXTM3U")) {
            throw new IOException("Invalid playlist");
        }
        Hls out = new Hls();
        String pending = null;
        boolean end = false, segment = false;
        for (String line : lines) {
            String s = line.trim();
            if (s.isEmpty()) continue;
            int colon = s.indexOf(':');
            String value = s.substring(colon + 1);
            if (s.startsWith("#EXT-X-KEY:") || s.startsWith("#EXT-X-SESSION-KEY:")) {
                if (!"NONE".equals(attr(value, "METHOD"))) throw new Unsupported("Encrypted or DRM-protected streams cannot be saved.");
            } else if (s.startsWith("#EXT-X-BYTERANGE") || s.startsWith("#EXT-X-DISCONTINUITY")
                    || s.startsWith("#EXT-X-GAP") || s.startsWith("#EXT-X-I-FRAMES-ONLY")) {
                throw new Unsupported("Byte ranges, gaps and discontinuities are unsupported.");
            } else if (s.startsWith("#EXT-X-MAP:")) {
                if (out.init != null || !out.segments.isEmpty() || value.contains("BYTERANGE=")
                        || attr(value, "URI").isEmpty()) throw new Unsupported("This stream uses an unsupported initialization segment.");
                out.init = resolve(base, attr(value, "URI"));
            } else if (s.startsWith("#EXT-X-STREAM-INF:")) {
                if (pending != null || segment) throw new IOException("Missing variant");
                pending = value;
            } else if (s.startsWith("#EXTINF:")) {
                if (pending != null || segment || end) throw new IOException("Missing fragment");
                try {
                    double duration = Double.parseDouble(value.split(",", 2)[0]);
                    if (!(duration > 0 && duration <= 86400)) throw new NumberFormatException();
                    out.seconds += duration;
                } catch (NumberFormatException e) {
                    throw new IOException("Invalid duration");
                }
                segment = true;
            } else if (s.equals("#EXT-X-ENDLIST")) {
                end = true;
            } else if (!s.startsWith("#")) {
                URI url = resolve(base, s);
                if (pending != null) {
                    if (out.variants.size() >= 64) throw new IOException("Too many variants");
                    out.variants.add(new Variant(url, pending));
                    pending = null;
                } else if (segment && !end && out.segments.size() < 10000) {
                    out.segments.add(url);
                    segment = false;
                } else throw new IOException("Invalid fragment");
            }
        }
        if (pending != null || segment || out.variants.isEmpty() == out.segments.isEmpty()) {
            throw new IOException("Incomplete or mixed playlist");
        }
        if (!out.segments.isEmpty() && !end) throw new Unsupported("Live video cannot be saved. Choose a completed recording.");
        return out;
    }
}
