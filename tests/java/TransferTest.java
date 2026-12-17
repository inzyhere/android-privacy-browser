package org.chromium.chrome.browser.inzy;

import static org.chromium.chrome.browser.inzy.FeatureTest.require;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

/** Offline response fixtures. No real media URLs, profiles or network access. */
public final class TransferTest {
    static final URI SOURCE = URI.create("https://cdn.example/video.mp4");

    static final class Response extends HttpURLConnection {
        final String data;
        final String tag;
        final String range;
        boolean closed;
        Response(String data, String tag, String range) throws IOException {
            super(SOURCE.toURL());
            this.data = data;
            this.tag = tag;
            this.range = range;
        }
        @Override public long getContentLengthLong() { return range == null ? 6 : data.length(); }
        @Override public String getHeaderField(String name) {
            return name.equals("ETag") ? tag : name.equals("Content-Range") ? range : null;
        }
        @Override public int getResponseCode() { return range == null ? 200 : 206; }
        @Override public InputStream getInputStream() throws IOException {
            if (data == null) throw new IOException("Server dropped connection");
            return new ByteArrayInputStream(data.getBytes(java.nio.charset.StandardCharsets.US_ASCII));
        }
        @Override public void disconnect() { closed = true; }
        @Override public boolean usingProxy() { return false; }
        @Override public void connect() {}
    }

    static void download(String expected, Response... replies) throws Exception {
        Path dest = Files.createTempFile("transfer-", ".tmp");
        try {
            ArrayDeque<Response> pending = new ArrayDeque<>(List.of(replies));
            try {
                MediaFetch.save(SOURCE, dest.toFile(), new AtomicBoolean(), percent -> {
                    require(percent >= 0 && percent <= 100);
                }, uri -> pending.removeFirst());
                require(expected != null && expected.equals(Files.readString(dest)));
            } catch (IOException e) {
                if (expected != null) throw e;
            }
            require(pending.isEmpty());
            for (Response response : replies) require(response.closed);
        } finally {
            Files.deleteIfExists(dest);
        }
    }

    public static void main(String[] args) throws Exception {
        String tag = "\"video-v1\"", next = "\"video-v2\"", range = "bytes 3-5/6";
        Response partial = new Response("abc", tag, null);
        Response resume = new Response("def", tag, range);
        download("abcdef", partial, resume);
        require("bytes=3-".equals(resume.getRequestProperty("Range")));
        require(tag.equals(resume.getRequestProperty("If-Range")));
        Response restart = new Response("ghijkl", next, null);
        download("ghijkl", new Response("abc", "W/" + tag, null), restart);
        require(restart.getRequestProperty("Range") == null);
        download("ghijkl", partial, new Response("ghijkl", next, null));
        download(null, partial, new Response("xyz", next, range), new Response("xyz", tag, "bytes 0-2/6"));
        download(null, partial, new Response(null, next, null), new Response("xyz", next, range));
        download(null, new Response("toolong", tag, null), new Response("", tag, null),
                new Response("short", tag, null));
        Transfers queue = new Transfers();
        Transfers.Job first = queue.start(1, "content://example/a");
        require(first != null && queue.start(2, "content://example/a") == null);
        Transfers.Job second = queue.start(3, "content://example/b");
        require(second != null && queue.start(4, null) == null);
        queue.cancel(1);
        require(first.cancelled.get() && !second.cancelled.get());
        queue.active.remove(first.id);
        require(queue.start(5, null) != null);
        queue.cancelAll();
        for (Transfers.Job job : queue.active.values()) require(job.cancelled.get());
        System.out.println("Passed concurrent downloads, cancellation, validator and range checks");
    }
}
