package org.chromium.chrome.browser.inzy;

import static org.chromium.chrome.browser.inzy.InzySettings.OPTIONS;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.widget.EditText;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;
import org.json.JSONTokener;

import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.WeakHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;

/** Activity-scoped Android UI. Keep Chromium tab and document ownership on the UI thread. */
public final class InzyController {
    public interface Host {
        Object tab();
        String page();
        String title();
        boolean privateTab();
        boolean filtered();
        boolean script(String expected, String code, boolean user, Consumer<String> result);
        boolean pick(Intent intent, Consumer<Uri> result);
        void navigate(String address);
        void reload();
        void clearSession();
    }

    private static final int READ = Intent.FLAG_GRANT_READ_URI_PERMISSION;
    private static final int WRITE = Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
    private static final int PERSIST = Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION;
    private static final String MEDIA_PROBE =
            "(() => { const s=new Set(); let p=false,c=0;"
            + " const a=u=>{if(u&&u.length<=8192&&s.size<32)s.add(u);};"
            + " for (const v of document.querySelectorAll('video')) {"
            + " if (v.mediaKeys){p=true;continue;} if (v.srcObject||++c>16) continue;"
            + " a(v.currentSrc); a(v.src);"
            + " for (const x of v.querySelectorAll('source[src]')){if(s.size===32)break;a(x.src);}"
            + " } return {protectedMedia:p,urls:[...s]}; })()";
    private final Activity activity;
    private final Host host;
    private final int videoId;
    private final SharedPreferences prefs;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Map<Object, Page> pages = new WeakHashMap<>();
    private AlertDialog dialog;
    private boolean destroyed;

    private static final class Page {
        final Map<String, String> media = new LinkedHashMap<>();
        String pendingUrl = "";
        boolean applied;
        boolean protectedMedia;
    }

    public InzyController(Activity activity, int videoId, Host host) {
        this.activity = activity;
        this.videoId = videoId;
        this.host = host;
        prefs = InzySettings.profile(activity);
    }

    public static boolean cleanLinks(Context context) {
        return InzySettings.profile(context).getBoolean("clean", true);
    }

    private boolean live() {
        return !destroyed && !activity.isFinishing() && !activity.isDestroyed();
    }

    private boolean active(Page page) {
        return live() && page != null && pages.get(host.tab()) == page;
    }

    private void toast(String message) {
        if (live()) Toast.makeText(activity, message, Toast.LENGTH_LONG).show();
    }

    private void show(AlertDialog.Builder builder, boolean sheet) {
        if (!live()) return;
        if (dialog != null) dialog.dismiss();
        dialog = builder.create();
        dialog.show();
        Window w = dialog.getWindow();
        if (w != null && sheet) {
            w.setGravity(Gravity.BOTTOM);
            w.setLayout(android.view.ViewGroup.LayoutParams.MATCH_PARENT,
                    android.view.ViewGroup.LayoutParams.WRAP_CONTENT);
        }
    }

    private void choose(String title, List<String> labels, Consumer<Integer> action) {
        show(new AlertDialog.Builder(activity).setTitle(title)
                .setItems(labels.toArray(new String[0]), (d, index) -> action.accept(index))
                .setNegativeButton("Cancel", null), true);
    }

    private void prompt(String title, String original, boolean password, Consumer<String> callback) {
        EditText entry = new EditText(activity);
        entry.setSingleLine(!title.startsWith("Site script"));
        if (password) entry.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        entry.setText(original);
        show(new AlertDialog.Builder(activity).setTitle(title).setView(entry)
                .setPositiveButton("Continue", (d, which) -> callback.accept(entry.getText().toString()))
                .setNegativeButton("Cancel", null), false);
    }

    public void hide() {
        View video = activity.findViewById(videoId);
        if (video != null) video.setVisibility(View.GONE);
        if (dialog != null) dialog.dismiss();
        dialog = null;
    }

    public void reset(Object tab) {
        pages.remove(tab);
        if (host.tab() == tab) hide();
    }

    public void destroy() {
        destroyed = true;
        hide();
        pages.clear();
        worker.shutdownNow();
    }

    public void candidate(Object tab, String url, String mime) {
        if (!live()) return;
        String format = MediaFetch.format(url, mime);
        if (format.isEmpty()) return;
        Page page = pages.computeIfAbsent(tab, key -> new Page());
        if (page.protectedMedia) return;
        if (page.media.containsKey(url)) {
            if (!mime.isEmpty()) page.media.put(url, format);
            return;
        }
        if (page.media.size() >= 32) return;
        page.media.put(url, format);
        if (host.tab() == tab) button(page);
    }

    private void button(Page page) {
        View icon = activity.findViewById(videoId);
        if (icon == null) return;
        boolean visible = active(page) && !page.media.isEmpty() && !Navigation.origin(host.page()).isEmpty();
        icon.setVisibility(visible ? View.VISIBLE : View.GONE);
        icon.setOnClickListener(v -> { if (active(page)) videos(page); });
    }

    public void inspect(Object tab) {
        if (!live() || host.tab() != tab) return;
        String url = host.page();
        String origin = Navigation.origin(url);
        if (origin.isEmpty()) { hide(); return; }
        Page page = pages.computeIfAbsent(tab, key -> new Page());
        button(page);
        if (page.protectedMedia || url.equals(page.pendingUrl)) return;
        boolean allowed = host.filtered();
        boolean first = !page.applied;
        String code = first
                ? PageTools.inspect(allowed && prefs.getBoolean("cosmetic", true),
                        allowed && prefs.getBoolean("consent", false),
                        allowed && prefs.getBoolean("strict", false))
                : MEDIA_PROBE;
        page.pendingUrl = url;
        if (!host.script(url, code, false, result -> {
            if (url.equals(page.pendingUrl)) page.pendingUrl = "";
            if (!active(page) || !url.equals(host.page())) return;
            try {
                JSONObject probe = new JSONObject(result);
                if (probe.getBoolean("protectedMedia")) {
                    excludeProtected(page);
                    return;
                }
                JSONArray urls = probe.getJSONArray("urls");
                page.applied = true;
                for (int i = 0; i < Math.min(32, urls.length()); ++i) candidate(tab, urls.optString(i), "");
            } catch (Exception ignored) {}
        })) {
            if (url.equals(page.pendingUrl)) page.pendingUrl = "";
        }
        if (!host.privateTab()) {
            String script = prefs.getString("script." + origin, "");
            if (!script.isEmpty()) {
                host.script(url, "if (!globalThis.inzyRan && window.origin === "
                        + JSONObject.quote(origin) + ") { globalThis.inzyRan=true; (0,eval)("
                        + JSONObject.quote(script) + "); }", true, ignored -> {});
            }
        }
    }

    public void tools() {
        Page page = pages.get(host.tab());
        List<String> names = new ArrayList<>();
        List<Runnable> actions = new ArrayList<>();
        if (!Navigation.origin(host.page()).isEmpty()) {
            names.add("Page videos");
            actions.add(() -> videos(page));
            names.add("Reader view");
            actions.add(this::reader);
            if (!host.privateTab()) {
                names.add("Manage site script");
                actions.add(this::siteScript);
                names.add("Save page to playlist");
                actions.add(this::addPage);
            }
        }
        if (!host.privateTab()) {
            names.add("Privacy protections");
            actions.add(this::privacy);
            names.add("Site script permissions");
            actions.add(this::scriptPermissions);
            names.add("Video download location");
            actions.add(this::destination);
            names.add("Encrypted backup and restore");
            actions.add(this::backupMenu);
        }
        if (!host.privateTab()) {
            names.add("Delete browsing data");
            actions.add(host::clearSession);
        }
        if (names.isEmpty()) {
            toast("Page tools are available on HTTPS sites");
            return;
        }
        choose("Privacy and page tools", names, i -> actions.get(i).run());
    }

    private void reader() {
        Page page = pages.get(host.tab());
        if (!host.script(host.page(), "(() => (document.querySelector('article, main, [role=main]')"
                + " || document.body)?.innerText.slice(0,200000))()", false, result -> {
            if (!active(page)) return;
            try {
                Object content = new JSONTokener(result).nextValue();
                if (content instanceof String && !((String) content).isEmpty()) {
                    show(new AlertDialog.Builder(activity).setTitle(host.title()).setMessage((String) content)
                            .setPositiveButton("Done", null), false);
                    return;
                }
            } catch (Exception ignored) {}
            toast("No readable article found");
        })) {
            toast("No readable article found");
        }
    }

    private void scriptPermissions() {
        if (host.privateTab()) return;
        List<String> sites = new ArrayList<>();
        for (String key : prefs.getAll().keySet()) {
            if (key.startsWith("script.")) sites.add(key.substring("script.".length()));
        }
        if (sites.isEmpty()) {
            toast("No sites have script permission. Add a script on an HTTPS page.");
            return;
        }
        java.util.Collections.sort(sites);
        choose("Sites with scripts", sites, index -> {
            if (host.privateTab()) return;
            String site = sites.get(index);
            show(new AlertDialog.Builder(activity).setTitle("Remove script for " + site + "?")
                    .setMessage("This removes the saved code and revokes permission for future page loads.")
                    .setPositiveButton("Remove", (dialog, which) -> {
                        if (host.privateTab()) return;
                        prefs.edit().remove("script." + site).apply();
                        if (site.equals(Navigation.origin(host.page()))) host.reload();
                    }).setNegativeButton("Cancel", null), false);
        });
    }

    private void siteScript() {
        if (host.privateTab()) return;
        String origin = Navigation.origin(host.page());
        if (origin.isEmpty()) return;
        String key = "script." + origin;
        prompt("Site script for " + origin + " · Clear to remove", prefs.getString(key, ""), false, code -> {
            if (!origin.equals(Navigation.origin(host.page())) || host.privateTab()) return;
            if (code.trim().isEmpty()) {
                prefs.edit().remove(key).apply();
                host.reload();
                return;
            }
            if (code.length() > 32768) { toast("Script exceeds 32K characters"); return; }
            show(new AlertDialog.Builder(activity).setTitle("Allow this script on " + origin + "?")
                    .setMessage("It can read and change this site, including private information. Only use code you trust.")
                    .setPositiveButton("Allow and reload", (d, which) -> {
                        if (host.privateTab() || !origin.equals(Navigation.origin(host.page()))) return;
                        prefs.edit().putString(key, code).apply();
                        host.reload();
                    }).setNegativeButton("Cancel", null), false);
        });
    }

    private void privacy() {
        InzySettings.protections(activity, host::reload);
    }

    private void pick(Intent intent, Consumer<Uri> callback) {
        if (!host.pick(intent, uri -> {
            if (live() && "content".equals(uri.getScheme())) callback.accept(uri);
        })) toast("Document picker unavailable");
    }

    private void forgetFolder() {
        String previous = prefs.getString("folder", "");
        prefs.edit().remove("folder").apply();
        if (!previous.isEmpty()) {
            try {
                activity.getContentResolver().releasePersistableUriPermission(Uri.parse(previous), READ | WRITE);
            } catch (SecurityException ignored) {}
        }
    }

    private void destination() {
        boolean ask = !prefs.contains("folder");
        choose("Video download location", List.of((ask ? "✓  " : "") + "Ask every time",
                (ask ? "" : "✓  ") + "Choose default folder"), index -> {
            if (index == 0) { forgetFolder(); return; }
            pick(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).addFlags(READ | WRITE | PERSIST), uri -> {
                try {
                    activity.getContentResolver().takePersistableUriPermission(uri, READ | WRITE);
                    if (!uri.toString().equals(prefs.getString("folder", ""))) forgetFolder();
                    prefs.edit().putString("folder", uri.toString()).apply();
                } catch (SecurityException e) { toast("Folder permission unavailable"); }
            });
        });
    }

    private void excludeProtected(Page page) {
        // A network response cannot reliably be attributed to one of several players.
        page.protectedMedia = true;
        page.media.clear();
        button(page);
    }

    private void videos(Page page) {
        if (!active(page)) { toast("Wait for the page to finish loading"); return; }
        // MediaKeys can be attached after the original document probe.
        if (!host.script(host.page(), "Array.from(document.querySelectorAll('video')).some(v => !!v.mediaKeys)",
                false, value -> {
                    if (!active(page)) return;
                    if ("true".equals(value)) excludeProtected(page);
                    if (page.protectedMedia) {
                        toast("DRM-protected media detected. Downloads are unavailable on this page.");
                    } else if (page.media.isEmpty()) {
                        toast("No supported video found. Play a public MP4, WebM, MKV or HLS video first.");
                    } else if ("false".equals(value)) {
                        listVideos(page);
                    } else toast("Unable to verify this video");
                })) {
            toast("Unable to verify this video");
        }
    }

    private void listVideos(Page page) {
        List<String> urls = new ArrayList<>(page.media.keySet());
        List<String> options = new ArrayList<>();
        for (String address : urls) {
            URI src = URI.create(address);
            options.add(page.media.get(address).toUpperCase(java.util.Locale.ROOT) + " · "
                    + src.getHost() + " · " + (options.size() + 1));
        }
        choose("Page videos", options, i -> {
            if (!active(page)) return;
            URI source = URI.create(urls.get(i));
            if ("m3u8".equals(page.media.get(urls.get(i)))) qualities(page, source);
            else preview(page, source, false, 0);
        });
    }

    private void qualities(Page page, URI source) {
        toast("Reading available qualities…");
        worker.execute(() -> {
            try {
                Hls manifest = MediaFetch.playlist(source);
                activity.runOnUiThread(() -> {
                    if (!active(page)) return;
                    if (manifest.variants.isEmpty()) {
                        summary(page, source, true, manifest.seconds, -1);
                        return;
                    }
                    List<String> labels = new ArrayList<>();
                    for (Hls.Variant variant : manifest.variants) {
                        labels.add(variant.label + " · " + variant.url.getHost());
                    }
                    choose("Available quality", labels, i -> {
                        Hls.Variant selected = manifest.variants.get(i);
                        if (active(page)) preview(page, selected.url, true, selected.bitsPerSecond);
                    });
                });
            } catch (Exception e) {
                activity.runOnUiThread(() -> {
                    if (active(page)) toast(e instanceof Hls.Unsupported
                            ? e.getMessage() : "Unable to read this HLS playlist. Check the link or format.");
                });
            }
        });
    }

    private void preview(Page page, URI source, boolean hls, long bitsPerSecond) {
        toast("Reading video details…");
        worker.execute(() -> {
            try {
                Hls list = hls ? MediaFetch.playlist(source) : null;
                if (list != null && list.segments.isEmpty()) throw new java.io.IOException();
                double seconds = hls ? list.seconds : 0;
                long bytes = hls ? (long) (seconds * bitsPerSecond / 8) : MediaFetch.size(source);
                activity.runOnUiThread(() -> summary(page, source, hls, seconds, bytes));
            } catch (Exception e) {
                activity.runOnUiThread(() -> {
                    if (active(page)) toast(e instanceof Hls.Unsupported
                            ? e.getMessage() : "This video cannot be saved");
                });
            }
        });
    }

    private void summary(Page page, URI source, boolean hls, double seconds, long bytes) {
        if (!active(page)) return;
        String description = source.getHost();
        if (seconds > 0) description += String.format(java.util.Locale.ROOT,
                " · %d:%02d", (int) seconds / 60, (int) seconds % 60);
        if (bytes > 0) description += " · " + (hls ? "approximately " : "")
                + android.text.format.Formatter.formatFileSize(activity, bytes);
        List<String> actions = new ArrayList<>();
        actions.add("Download " + (hls ? "MP4" : page.media.get(source.toString())));
        actions.add("Show video on page");
        if (!host.privateTab()) actions.add("Save page to playlist");
        choose(description, actions, i -> {
            if (!active(page)) return;
            if (i == 0) save(page, source, hls);
            else if (i == 2) addPage();
            else {
                String script = "(() => {const url=" + JSONObject.quote(source.toString())
                        + ";const all=[...document.querySelectorAll('video')];"
                        + "const v=all.find(x => x.currentSrc===url || x.src===url || "
                        + "[...x.querySelectorAll('source')].some(s=>s.src===url))"
                        + " || (all.length===1 ? all[0] : null);"
                        + "if(!v) return false;v.controls=true;v.scrollIntoView({block:'center'});"
                        + "v.play().catch(()=>{});return true;})()";
                if (!host.script(host.page(), script, false, result -> {
                    if (active(page) && !"true".equals(result)) toast("No matching player on page");
                })) {
                    toast("No matching player on page");
                }
            }
        });
    }

    private void save(Page page, URI source, boolean hls) {
        if (!active(page) || page.protectedMedia) return;
        boolean incognito = host.privateTab();
        String ext = hls ? "mp4" : page.media.get(source.toString());
        if (ext == null || ext.equals("m3u8")) return;
        String mime = "mkv".equals(ext) ? "video/x-matroska" : "video/" + ext;
        String title = incognito ? "Private downloads remain on this device" : "Save video from " + source.getHost();
        prompt(title, incognito ? "Video" : safeName(host.title()), false, input -> {
            if (!active(page)) return;
            String name = safeName(input) + "." + ext;
            String tree = incognito ? "" : prefs.getString("folder", "");
            Intent start = new Intent(activity, MediaSaveService.class)
                    .putExtra("source", source.toString()).putExtra("hls", hls)
                    .putExtra("mime", mime).putExtra("name", name);
            Consumer<Uri> begin = uri -> {
                if (!active(page) || page.protectedMedia) return;
                try { activity.startForegroundService(start.setData(uri)); }
                catch (RuntimeException e) { toast("Cannot start the download"); }
            };
            if (!tree.isEmpty()) {
                for (android.content.UriPermission grant : activity.getContentResolver().getPersistedUriPermissions()) {
                    if (tree.equals(grant.getUri().toString()) && grant.isWritePermission()) {
                        start.putExtra("folder", true);
                        begin.accept(grant.getUri());
                        return;
                    }
                }
                forgetFolder();
            }
            pick(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType(mime).putExtra(Intent.EXTRA_TITLE, name), begin);
        });
    }

    private static String safeName(String input) {
        String safe = input.replaceAll("[^\\p{L}\\p{N} _-]", " ").trim();
        return safe.isEmpty() ? "Video" : safe.substring(0, Math.min(90, safe.length()));
    }

    private JSONArray library() {
        try { return new JSONArray(prefs.getString("library", "[]")); }
        catch (Exception bad) { return new JSONArray(); }
    }

    private void addPage() {
        if (host.privateTab()) return;
        String url = Navigation.pageLink(host.page());
        if (url.isEmpty()) { toast("This address may contain a private token"); return; }
        addEntry(host.title(), url, false);
    }

    private void addEntry(String title, String url, boolean file) {
        prompt("Playlist name", "Watch later", false, group -> {
            if (host.privateTab()) return;
            try {
                JSONArray items = library();
                for (int i = 0; i < items.length(); ++i) {
                    JSONObject saved = items.getJSONObject(i);
                    if (safeName(group).equals(saved.getString("group"))
                            && url.equals(saved.getString("url"))) {
                        toast("Already in this playlist");
                        return;
                    }
                }
                if (items.length() >= 500) { toast("Playlist library full"); return; }
                JSONObject item = new JSONObject().put("group", safeName(group))
                        .put("title", safeName(title)).put("url", url).put("file", file);
                items.put(item);
                prefs.edit().putString("library", items.toString()).apply();
                toast("Added to " + item.getString("group"));
            } catch (Exception e) { toast("Could not save item"); }
        });
    }

    public void playlists() {
        if (host.privateTab()) return;
        JSONArray items = library();
        List<String> groups = new ArrayList<>();
        for (int i = 0; i < items.length(); ++i) {
            String name = items.optJSONObject(i).optString("group");
            if (!groups.contains(name)) groups.add(name);
        }
        List<String> labels = new ArrayList<>(groups);
        labels.add("Add downloaded video…");
        choose("Playlists", labels, index -> {
            if (index == groups.size()) {
                pick(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("video/*")
                        .addCategory(Intent.CATEGORY_OPENABLE).addFlags(READ | PERSIST), uri -> {
                    if (host.privateTab()) return;
                    try {
                        activity.getContentResolver().takePersistableUriPermission(uri, READ);
                        prompt("Video title", "Video", false, title -> addEntry(title, uri.toString(), true));
                    } catch (SecurityException e) { toast("Choose a file with persistent access"); }
                });
            } else showGroup(items, groups.get(index));
        });
    }

    private void showGroup(JSONArray items, String name) {
        List<Integer> indices = new ArrayList<>();
        List<String> titles = new ArrayList<>();
        for (int i = 0; i < items.length(); ++i) {
            JSONObject item = items.optJSONObject(i);
            if (!name.equals(item.optString("group"))) continue;
            indices.add(i);
            titles.add(item.optString("title") + (item.optBoolean("file") ? "  ·  Offline" : "  ·  Page"));
        }
        choose(name, titles, choice -> {
            int index = indices.get(choice);
            JSONObject item = items.optJSONObject(index);
            String address = item.optString("url");
            boolean file = item.optBoolean("file");
            choose(titles.get(choice), List.of(file ? "Play" : "Open page", "Remove"), action -> {
                if (host.privateTab()) return;
                if (action == 1) {
                    items.remove(index);
                    prefs.edit().putString("library", items.toString()).apply();
                    if (file && !items.toString().contains(JSONObject.quote(address))) {
                        try { activity.getContentResolver().releasePersistableUriPermission(Uri.parse(address), READ); }
                        catch (SecurityException ignored) {}
                    }
                } else if (file && address.startsWith("content://")) {
                    activity.startActivity(new Intent(activity, PlayerActivity.class).setData(Uri.parse(address)));
                } else if (!file && !Navigation.origin(address).isEmpty()) host.navigate(address);
            });
        });
    }

    private void backupMenu() {
        choose("Protection options and playlist links", List.of("Export encrypted backup", "Restore and merge"),
                index -> {
            boolean save = index == 0;
            Intent request = new Intent(save ? Intent.ACTION_CREATE_DOCUMENT : Intent.ACTION_OPEN_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE).setType(save ? "application/octet-stream" : "*/*");
            if (save) request.putExtra(Intent.EXTRA_TITLE, "Inzy.inz");
            pick(request, uri -> prompt("Backup password · 10+ characters", "", true, text -> {
                if (host.privateTab()) return;
                worker.execute(() -> {
                    boolean done = false;
                    try {
                        if (save) {
                            byte[] bytes = Backup.crypt(true, text.toCharArray(), exportData());
                            try (OutputStream out = activity.getContentResolver().openOutputStream(uri, "wt")) {
                                if (out == null) throw new java.io.IOException();
                                out.write(bytes);
                            }
                        } else {
                            try (InputStream in = activity.getContentResolver().openInputStream(uri)) {
                                byte[] encoded = MediaFetch.read(in, Backup.LIMIT + 48);
                                restore(Backup.crypt(false, text.toCharArray(), encoded));
                            }
                        }
                        done = true;
                    } catch (Exception ignored) {}
                    String result = done ? (save ? "Backup saved" : "Backup restored")
                            : "Check your file, password and storage access";
                    activity.runOnUiThread(() -> toast(result));
                });
            }));
        });
    }

    private byte[] exportData() throws Exception {
        JSONObject root = new JSONObject().put("version", 1);
        JSONArray items = library(), links = new JSONArray();
        for (int i = 0; i < items.length(); ++i) {
            JSONObject item = items.getJSONObject(i);
            if (item.getBoolean("file")) continue;
            String link = Navigation.pageLink(item.getString("url"));
            if (!link.isEmpty()) links.put(new JSONObject().put("file", false)
                    .put("group", item.getString("group")).put("title", item.getString("title"))
                    .put("url", link));
        }
        for (int i = 0; i < OPTIONS.length; i++) {
            root.put(OPTIONS[i], prefs.getBoolean(OPTIONS[i], i == 0 || i == 3));
        }
        return root.put("links", links).toString().getBytes(StandardCharsets.UTF_8);
    }

    private void restore(byte[] plaintext) throws Exception {
        JSONObject root = new JSONObject(new String(plaintext, StandardCharsets.UTF_8));
        if (root.getInt("version") != 1) throw new java.io.IOException();
        JSONArray links = root.getJSONArray("links"), merged = library();
        LinkedHashSet<String> seen = new LinkedHashSet<>();
        for (int i = 0; i < merged.length(); ++i) seen.add(merged.getJSONObject(i).toString());
        for (int i = 0; i < links.length(); ++i) {
            JSONObject entry = links.getJSONObject(i);
            String link = Navigation.pageLink(entry.getString("url"));
            if (link.isEmpty() || link.length() > 8192) throw new java.io.IOException();
            JSONObject clean = new JSONObject().put("group", safeName(entry.getString("group")))
                    .put("title", safeName(entry.getString("title"))).put("url", link).put("file", false);
            if (seen.add(clean.toString())) merged.put(clean);
            if (merged.length() > 500) throw new java.io.IOException();
        }
        SharedPreferences.Editor edit = prefs.edit();
        for (String key : OPTIONS) edit.putBoolean(key, root.getBoolean(key));
        if (!edit.putString("library", merged.toString()).commit()) throw new java.io.IOException();
    }
}
