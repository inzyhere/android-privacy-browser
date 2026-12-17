package org.chromium.chrome.browser.inzy;

import java.io.IOException;
import java.net.URI;
import java.util.Arrays;
import java.security.GeneralSecurityException;

public final class FeatureTest {
    private static final URI BASE = URI.create("https://cdn.example/v/master.m3u8");
    static void require(boolean ok) {
        if (!ok) throw new AssertionError();
    }
    static void rejects(String source) throws Exception {
        try {
            Hls.parse(BASE, "#EXTM3U\n" + source);
            throw new AssertionError(source);
        } catch (IOException rejected) {}
    }

    public static void main(String[] args) throws Exception {
        String root = "https://example.org/watch?";
        for (String tag : new String[]{"utm_source", "utm_campaign", "utm_medium", "utm_term",
                "utm_content", "utm_id", "gclid", "fbclid", "yclid", "mc_eid"}) {
            for (String query : new String[]{"x=1&x=2", "q=a+%2Fb", "q=a%20b", "x=a=b", "ref=utm_id",
                    "empty=", "q=%26", "q=%F0%9F%8E%89", "q=a%2fb", "utm_custom=a"}) {
                for (String guard : new String[]{"", "&sig=x", "&X-Amz-Signature=x",
                        "&X-Goog-Signature=x", "&state=s", "&code=c", "&policy=x",
                        "&access_token=x", "&%73ignature=x"}) {
                    for (String frag : new String[]{"", "#part", "#?utm_id=x"}) {
                        for (String val : new String[]{"", "abc", "%FF"}) {
                            String url = root + tag + "=" + val + "&" + query + guard + frag;
                            String expected = guard.isEmpty() ? root + query + frag : url;
                            require(Navigation.clean(url).equals(expected));
                            require(Navigation.clean(expected).equals(expected));
                        }
                    }
                }
            }
        }
        require(Navigation.clean(root + "UTM_SOURCE=x&fbcl%69d=y").equals("https://example.org/watch"));
        require(Navigation.origin("https://name@host.example/").isEmpty());
        for (String key : new String[]{"token","session","session_id","sid","authkey","id_token","apikey"}) {
            require(Navigation.pageLink(root + key + "=x").isEmpty());
        }
        require(Navigation.pageLink("https://example.org/video;jsessionid=x").isEmpty());
        require(Navigation.pageLink(root + "v=movie&utm_id=2#frag").equals(root + "v=movie"));
        Hls master = Hls.parse(BASE, "#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=2400000,"
                + "CODECS=\"avc1.4d,mp4a.40\",RESOLUTION=1280x720\n720.m3u8?t=abc\n");
        require(master.variants.get(0).label.equals("720p · 2400 kb/s"));
        require(master.variants.get(0).url.toString().equals("https://cdn.example/v/720.m3u8?t=abc"));
        String media = "#EXTINF:2.5,\n1.ts\n#EXTINF:3,\n2.ts\n#EXT-X-ENDLIST";
        Hls vod = Hls.parse(BASE,"#EXTM3U\n#EXT-X-MAP:URI=\"init.mp4\"\n" + media);
        require(vod.segments.size() == 2 && vod.seconds == 5.5 && vod.init.equals(BASE.resolve("init.mp4")));
        for (String kind : new String[]{"DRM", "Live", "Byte ranges"}) {
            String input = kind.equals("DRM") ? "#EXT-X-KEY:METHOD=SAMPLE-AES\n" + media
                    : kind.equals("Live") ? media.replace("#EXT-X-ENDLIST", "")
                    : "#EXT-X-BYTERANGE:100\n" + media;
            try {
                Hls.parse(BASE, "#EXTM3U\n" + input);
                throw new AssertionError("Accepted " + kind);
            } catch (Hls.Unsupported e) {
                require(e.getMessage().contains(kind));
            }
        }
        rejects(media.replace("#EXT-X-ENDLIST",""));
        rejects("#EXT-X-KEY:METHOD=AES-128\n" + media);
        rejects("#EXT-X-BYTERANGE:3\n" + media);
        rejects(media.replace("1.ts","file:///cache"));
        rejects(media.replace("1.ts","https://user@x.com/"));
        rejects(media.replace("2.5","NaN"));
        rejects("#EXT-X-STREAM-INF:AUDIO=\"group\"\nvideo.m3u8");
        rejects("#EXTINF:3,\n#EXT-X-ENDLIST");
        require(MediaFetch.format("https://cdn.example/video.MP4?t=1").equals("mp4"));
        require(MediaFetch.format("https://cdn.example/video.m3u8#x").isEmpty());
        String cdn = "https://cdn.example/stream?id=77";
        require(MediaFetch.format(cdn, "video/mp4").equals("mp4"));
        require(MediaFetch.format(cdn, "VIDEO/WEBM; codecs=vp9").equals("webm"));
        require(MediaFetch.format(cdn, "video/x-matroska").equals("mkv"));
        require(MediaFetch.format(cdn, "application/vnd.apple.mpegurl").equals("m3u8"));
        require(MediaFetch.format(cdn, "video/mp2t").isEmpty());
        require(MediaFetch.format(cdn, "application/dash+xml").isEmpty());
        require(MediaFetch.format("http://cdn.example/video", "video/mp4").isEmpty());
        require(MediaFetch.format("https://user@host.example/video", "video/mp4").isEmpty());
        require(MediaFetch.format("file:///local.mp4").isEmpty());
        require(MediaFetch.format("https://user:pass@cdn.example/film.webm").isEmpty());
        require(MediaFetch.format("https://example.org/?name=x.mkv").isEmpty());
        require(MediaFetch.size(URI.create("https://127.0.0.1/file.mp4")) == -1);
        require(MediaFetch.size(URI.create("https://[::1]/file.mp4")) == -1);
        require(MediaFetch.size(URI.create("https://192.168.1.2/file.mp4")) == -1);
        try {
            MediaFetch.read(new java.io.ByteArrayInputStream(new byte[1025]), 1024);
            throw new AssertionError("Oversized manifest accepted");
        } catch (IOException rejected) {}
        String password = "sample testing 42";
        byte[] plain = "settings".getBytes("UTF-8");
        byte[] box = Backup.crypt(true, password.toCharArray(), plain);
        require(Arrays.equals(plain, Backup.crypt(false, password.toCharArray(), box)));
        require(!Arrays.equals(box, Backup.crypt(true, password.toCharArray(), plain)));
        try {
            Backup.crypt(false, "different passphrase".toCharArray(), box);
            throw new AssertionError("Wrong password accepted");
        } catch (GeneralSecurityException rejected) {}
        box[box.length-1] ^= 1;
        try {
            Backup.crypt(false, password.toCharArray(), box);
            throw new AssertionError("Accepted tampering");
        } catch (GeneralSecurityException rejected) {}
        System.out.println("Passed navigation matrix (8100), HLS and encrypted backup checks");
    }
}
