package org.chromium.chrome.browser.inzy;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.net.ssl.HttpsURLConnection;

/** User-requested public files only. No browser cookies, redirects or credential replay. */
final class MediaFetch {
    interface Progress { void update(int percent); }

    static String format(String address) {
        return format(address, "");
    }

    // A signed CDN URL can point at a video without having a filename or extension.
    static String format(String address, String mime) {
        if (address == null || address.length() > 8192 || Navigation.origin(address).isEmpty()) return "";
        URI uri = URI.create(address);
        if (uri.getFragment() != null || (uri.getPort() != -1 && uri.getPort() != 443)) return "";
        if (mime != null && !mime.isEmpty()) {
            switch (mime.split(";", 2)[0].trim().toLowerCase(Locale.ROOT)) {
                case "video/mp4": return "mp4";
                case "video/webm": return "webm";
                case "video/x-matroska":
                case "video/matroska": return "mkv";
                case "application/vnd.apple.mpegurl":
                case "application/x-mpegurl":
                case "audio/x-mpegurl":
                case "audio/mpegurl": return "m3u8";
                default: return "";
            }
        }
        String path = uri.getPath().toLowerCase(Locale.ROOT);
        for (String type : new String[]{"mp4", "webm", "mkv", "m3u8"}) {
            if (path.endsWith("." + type)) return type;
        }
        return "";
    }

    private static HttpsURLConnection open(URI url) throws IOException {
        if (Navigation.origin(url.toString()).isEmpty()
                || (url.getPort() != -1 && url.getPort() != 443)) throw new IOException("HTTPS required");
        for (InetAddress addr : InetAddress.getAllByName(url.getHost())) {
            byte[] ip = addr.getAddress();
            if (addr.isLoopbackAddress() || addr.isAnyLocalAddress() || addr.isSiteLocalAddress()
                    || addr.isLinkLocalAddress() || addr.isMulticastAddress()
                    || (ip.length == 16 && (ip[0] & 0xfe) == 0xfc)
                    || (ip.length == 4 && ip[0] == 100 && (ip[1] & 0xc0) == 64)) {
                throw new IOException("Public media only");
            }
        }
        HttpsURLConnection c = (HttpsURLConnection) url.toURL().openConnection();
        c.setRequestProperty("Accept-Encoding", "identity");
        c.setInstanceFollowRedirects(false);
        c.setUseCaches(false);
        c.setConnectTimeout(12000);
        c.setReadTimeout(20000);
        return c;
    }

    // Called only after the user selects a direct file. Some servers reject HEAD.
    static long size(URI uri) {
        try {
            HttpsURLConnection c = open(uri);
            try {
                c.setRequestMethod("HEAD");
                c.setConnectTimeout(4000);
                c.setReadTimeout(4000);
                return c.getResponseCode() == 200 ? c.getContentLengthLong() : -1;
            } finally {
                c.disconnect();
            }
        } catch (IOException unavailable) {
            return -1;
        }
    }

    static Hls playlist(URI uri) throws IOException {
        HttpsURLConnection c = open(uri);
        try {
            if (c.getResponseCode() != 200) throw new IOException("Playlist unavailable");
            try (InputStream in = c.getInputStream()) {
                return Hls.parse(uri, new String(read(in, Hls.MAX_BYTES), StandardCharsets.UTF_8));
            }
        } finally {
            c.disconnect();
        }
    }

    static byte[] read(InputStream in, int limit) throws IOException {
        if (in == null) throw new IOException("No input");
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        for (int n; (n = in.read(buf)) != -1;) {
            if (n + out.size() > limit) throw new IOException("File too large");
            out.write(buf, 0, n);
        }
        return out.toByteArray();
    }

    // Retry an interrupted transfer only with a strong validator and a matching range.
    static void save(URI url, File dest, AtomicBoolean cancelled, Progress progress) throws IOException {
        save(url, dest, cancelled, progress, MediaFetch::open);
    }

    interface Connection { HttpURLConnection open(URI url) throws IOException; }

    static void save(URI url, File dest, AtomicBoolean cancelled, Progress progress,
            Connection connection) throws IOException {
        String etag = null;
        long length = -1;
        for (int attempt = 0; attempt < 3 && !cancelled.get(); attempt++) {
            long offset = etag == null ? 0 : dest.length();
            if (Thread.currentThread().isInterrupted()) throw new IOException("Interrupted");
            HttpURLConnection c = connection.open(url);
            try {
                if (offset > 0) {
                    c.setRequestProperty("Range", "bytes=" + offset + "-");
                    c.setRequestProperty("If-Range", etag);
                }
                int status = c.getResponseCode();
                String acceptedTag = etag;
                if (status == 200) {
                    offset = 0;
                    length = c.getContentLengthLong();
                    String tag = c.getHeaderField("ETag");
                    // Do not associate a new validator with old bytes if opening the body fails.
                    etag = null;
                    acceptedTag = tag != null && tag.matches("\"[!#-~]*\"") ? tag : null;
                } else if (status != 206 || offset == 0 || length <= 0
                        || !etag.equals(c.getHeaderField("ETag"))
                        || !("bytes " + offset + "-" + (length - 1) + "/" + length)
                                .equals(c.getHeaderField("Content-Range"))) {
                    throw new IOException("Unavailable or changed file");
                }
                String encoding = c.getContentEncoding();
                if (encoding != null && !"identity".equalsIgnoreCase(encoding)) {
                    throw new IOException("Unexpected content encoding");
                }
                String type = c.getContentType();
                if (type != null && type.toLowerCase(Locale.ROOT).startsWith("text/")) {
                    throw new IOException("Not video");
                }
                try (InputStream in = c.getInputStream();
                        OutputStream out = new FileOutputStream(dest, offset > 0)) {
                    etag = acceptedTag;
                    byte[] buf = new byte[65536];
                    long count = offset;
                    int last = -1;
                    for (int n; (n = in.read(buf)) != -1;) {
                        if (cancelled.get() || Thread.currentThread().isInterrupted()) {
                            throw new IOException("Cancelled");
                        }
                        if (length >= 0 && n > length - count) throw new IOException("Excess bytes");
                        out.write(buf, 0, n);
                        count += n;
                        if (length > 0) {
                            int value = (int) (count * 100 / length);
                            if (value != last) progress.update(last = value);
                        }
                    }
                    if (count == 0 || (length >= 0 && count != length)) throw new IOException("Incomplete");
                    return;
                }
            } catch (IOException e) {
                if (attempt == 2 || cancelled.get() || Thread.currentThread().isInterrupted()) throw e;
                if (length <= 0 || dest.length() >= length) etag = null;
            } finally {
                c.disconnect();
            }
        }
        throw new IOException("Cancelled");
    }
}
