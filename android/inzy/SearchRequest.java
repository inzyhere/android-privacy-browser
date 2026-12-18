package org.chromium.chrome.browser.inzy;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

/** Fixed, user-selected Google destinations. No page address, file path or account identifiers. */
final class SearchRequest {
    static final String GEMINI = "https://gemini.google.com/app";
    static final int MAX_QUERY = 2048;
    static final int MAX_FILE = 20 * 1024 * 1024;
    static final int MAX_EDGE = 1600;

    private SearchRequest() {}

    static String aiMode(String input) {
        String query = input.trim();
        if (query.isEmpty() || query.length() > MAX_QUERY) throw new IllegalArgumentException();
        try {
            return "https://www.google.com/search?udm=50&q=" + URLEncoder.encode(query, "UTF-8");
        } catch (java.io.UnsupportedEncodingException impossible) {
            throw new AssertionError(impossible);
        }
    }

    // Content providers can omit or misreport the file length.
    static byte[] readImage(InputStream input) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        byte[] buffer = new byte[32768];
        for (int n; (n = input.read(buffer)) != -1;) {
            if (n == 0 || n > MAX_FILE - bytes.size() || Thread.currentThread().isInterrupted()) {
                throw new IOException("Invalid or oversized image");
            }
            bytes.write(buffer, 0, n);
        }
        if (bytes.size() == 0) throw new IOException("Empty image");
        return bytes.toByteArray();
    }

    /** Mirrors Chromium's NTP lens_form file submission without prewarming or client data. */
    static final class Lens {
        final String url;
        final String contentType;
        final byte[] body;

        Lens(byte[] jpeg, int width, int height) {
            if (width < 1 || height < 1 || Math.max(width, height) > MAX_EDGE
                    || jpeg.length == 0 || jpeg.length > MAX_FILE) throw new IllegalArgumentException();
            url = "https://lens.google.com/v3/upload?ep=cntpubb&re=df&s=4&vpw=" + width
                    + "&vph=" + height;
            String boundary = "----Inzy" + UUID.randomUUID();
            contentType = "multipart/form-data; boundary=" + boundary;
            byte[] header = ("--" + boundary + "\r\nContent-Disposition: form-data; "
                    + "name=\"encoded_image\"; filename=\"image.jpg\"\r\n"
                    + "Content-Type: image/jpeg\r\n\r\n").getBytes(StandardCharsets.US_ASCII);
            byte[] trailer = ("\r\n--" + boundary + "--\r\n").getBytes(StandardCharsets.US_ASCII);
            body = new byte[header.length + jpeg.length + trailer.length];
            System.arraycopy(header, 0, body, 0, header.length);
            System.arraycopy(jpeg, 0, body, header.length, jpeg.length);
            System.arraycopy(trailer, 0, body, header.length + jpeg.length, trailer.length);
        }
    }
}
