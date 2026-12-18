package org.chromium.chrome.browser.inzy;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.net.URI;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class SearchRequestTest {
    private static void check(boolean result) {
        if (!result) throw new AssertionError();
    }

    private static void rejectQuestion(String question) {
        try {
            SearchRequest.aiMode(question);
            throw new AssertionError();
        } catch (IllegalArgumentException expected) {}
    }

    private static void rejectImage(byte[] bytes) {
        try {
            SearchRequest.readImage(new ByteArrayInputStream(bytes));
            throw new AssertionError();
        } catch (IOException expected) {}
    }

    public static void main(String[] args) throws Exception {
        for (String text : new String[] {"नमस्ते दुनिया 🌍", "C++ & Python? #2", "&udm=1&q=%20",
                "https://example.invalid/a?token=x", "x".repeat(SearchRequest.MAX_QUERY)}) {
            URI url = URI.create(SearchRequest.aiMode(" " + text + " "));
            check("https".equals(url.getScheme()) && "www.google.com".equals(url.getAuthority()));
            check("/search".equals(url.getPath()) && url.getFragment() == null);
            String[] params = url.getRawQuery().split("&");
            check(params.length == 2 && params[0].equals("udm=50") && params[1].startsWith("q="));
            check(URLDecoder.decode(params[1].substring(2), StandardCharsets.UTF_8).equals(text));
        }
        rejectQuestion("  \n");
        rejectQuestion("x".repeat(SearchRequest.MAX_QUERY + 1));
        check(SearchRequest.GEMINI.equals("https://gemini.google.com/app"));

        byte[] photo = {(byte) 255, (byte) 216, 13, 10, 0, (byte) 255, (byte) 217};
        check(Arrays.equals(photo, SearchRequest.readImage(new ByteArrayInputStream(photo))));
        rejectImage(new byte[0]);
        rejectImage(new byte[SearchRequest.MAX_FILE + 1]);
        SearchRequest.Lens lens = new SearchRequest.Lens(photo, 640, 480);
        check(lens.url.equals("https://lens.google.com/v3/upload?ep=cntpubb&re=df&s=4&vpw=640&vph=480"));
        check(lens.contentType.startsWith("multipart/form-data; boundary="));
        String boundary = lens.contentType.split("=")[1];
        String body = new String(lens.body, StandardCharsets.ISO_8859_1);
        check(body.equals("--" + boundary + "\r\nContent-Disposition: form-data; "
                + "name=\"encoded_image\"; filename=\"image.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n"
                + new String(photo, StandardCharsets.ISO_8859_1) + "\r\n--" + boundary + "--\r\n"));
        check(!lens.contentType.equals(new SearchRequest.Lens(photo, 2, 2).contentType));
        for (int size : new int[] {0, -1, SearchRequest.MAX_EDGE + 1}) {
            try {
                new SearchRequest.Lens(photo, size, 1);
                throw new AssertionError();
            } catch (IllegalArgumentException expected) {}
        }
        System.out.println("AI Mode URL encoding, Gemini destination and Lens multipart checks passed");
    }
}
