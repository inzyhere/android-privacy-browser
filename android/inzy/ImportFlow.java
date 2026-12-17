package org.chromium.chrome.browser.inzy;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.KeyguardManager;
import android.content.Intent;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.widget.Toast;

import java.io.InputStream;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;

/** Settings-scoped SAF picker. Only counts appear in the UI. Never persist the selected URI. */
public final class ImportFlow {
    public interface Target {
        boolean available();
        boolean ready(ImportData.Kind kind);
        int write(ImportData.Kind kind, List<ImportData.Row> rows);
        void close();
    }

    private enum Step { IDLE, FILE, READING, REVIEW, UNLOCK, WRITING, DESTROYED }
    private final Activity activity;
    private final Target target;
    private final Consumer<Intent> launch;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private Step step = Step.IDLE;
    private ImportData.Kind kind;
    private ImportData data;
    private AlertDialog dialog;
    private int position, accepted, attempts;
    private long generation;

    public ImportFlow(Activity activity, Target target, Consumer<Intent> launch) {
        this.activity = activity;
        this.target = target;
        this.launch = launch;
    }

    private boolean active() {
        return step != Step.DESTROYED && !activity.isFinishing()
                && !activity.isDestroyed() && target.available();
    }

    public void show() {
        if (step != Step.IDLE || !active()) return;
        ImportData.Kind[] kinds = ImportData.Kind.values();
        String[] items = new String[kinds.length + 1];
        for (int i = 0; i < kinds.length; i++) items[i] = kinds[i].label;
        items[kinds.length] = "Sign in to a Google account on the web";
        dialog = new AlertDialog.Builder(activity).setTitle("Import browser data")
                .setItems(items, (d, i) -> {
                    if (i == kinds.length) signIn();
                    else instructions(kinds[i]);
                }).setNegativeButton("Cancel", null).show();
    }

    private void signIn() {
        dialog = new AlertDialog.Builder(activity).setTitle("Sign in on the web")
                .setMessage("Open accounts.google.com in Inzy. Google handles sign-in. This does "
                        + "not transfer Chrome sync, cookies, passkeys or active sessions.")
                .setPositiveButton("Open Google", (d, which) -> {
                    if (!active()) return;
                    try {
                        activity.startActivity(new Intent(Intent.ACTION_VIEW,
                                Uri.parse("https://accounts.google.com/AccountChooser"))
                                .setPackage(activity.getPackageName()).addCategory(Intent.CATEGORY_BROWSABLE));
                    } catch (RuntimeException unavailable) {
                        toast("Open accounts.google.com in a regular tab");
                    }
                }).setNegativeButton("Cancel", null).show();
    }

    private void instructions(ImportData.Kind selected) {
        kind = selected;
        String message;
        switch (kind) {
            case LOGINS:
                message = "Select a passwords CSV exported by Chrome, Google Password Manager, "
                        + "Edge, Brave or Firefox. Website usernames and passwords go to Inzy’s "
                        + "local password manager. Existing logins are kept. Passkeys and sessions "
                        + "stay with the original browser.\n\nThe CSV contains readable passwords. "
                        + "Use your own trusted file and delete the export after checking the import.";
                break;
            case ADDRESSES:
                message = "Select an addresses or contacts CSV, or a JSON export with autofill profiles. "
                        + "Use two-letter countries, for example IN. A missing country uses your device region. "
                        + "Addresses are saved locally for Autofill.";
                break;
            case HISTORY:
                message = "Choose Chrome Takeout BrowserHistory.json, Google Search MyActivity.json "
                        + "or a history CSV with URL and timestamp. Only the latest eligible visit per URL "
                        + "within 90 days is included. Searches appear as history links. No search is run.";
                break;
            default:
                message = "Choose a bookmarks HTML export from Chrome, Firefox, Edge or Brave, "
                        + "or a URL and title CSV. Web links are added to Mobile bookmarks without "
                        + "their original folders. Existing bookmarks are kept.";
        }
        dialog = new AlertDialog.Builder(activity).setTitle(kind.label)
                .setMessage(message + "\n\nChoose one unzipped UTF-8 file, up to 32 MB. "
                        + "You can review the count before saving.")
                .setPositiveButton("Choose file", (d, which) -> {
                    if (!active()) return;
                    step = Step.FILE;
                    start(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                            .addCategory(Intent.CATEGORY_OPENABLE)
                            .setType("*/*").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));
                }).setNegativeButton("Cancel", null).show();
    }

    private void start(Intent intent) {
        try { launch.accept(intent); }
        catch (RuntimeException unavailable) { finish("System action unavailable"); }
    }

    public void result(int status, Intent result) {
        if (!active() || (step != Step.FILE && step != Step.UNLOCK)) return;
        if (status != Activity.RESULT_OK) { finish("Import cancelled"); return; }
        if (step == Step.UNLOCK) { begin(); return; }
        Uri uri = result == null ? null : result.getData();
        if (uri == null || !"content".equals(uri.getScheme())) {
            finish("Choose a document from the Android file picker");
            return;
        }
        step = Step.READING;
        long request = ++generation;
        ImportData.Kind selected = kind;
        dialog = new AlertDialog.Builder(activity).setTitle("Reading export…")
                .setMessage("No data has been saved.")
                .setNegativeButton("Cancel", (d, i) -> finish(null))
                .setOnCancelListener(d -> finish(null)).show();
        worker.execute(() -> {
            try (InputStream in = activity.getContentResolver().openInputStream(uri)) {
                ImportData parsed = ImportData.read(selected, in, System.currentTimeMillis());
                ui.post(() -> {
                    if (!active() || step != Step.READING || generation != request) {
                        parsed.clear();
                        return;
                    }
                    review(parsed);
                });
            } catch (Exception error) {
                ui.post(() -> {
                    if (step == Step.READING && request == generation) {
                        finish("Check file access, format and size. Limit per file is "
                                + selected.limit + " entries.");
                    }
                });
            }
        });
    }

    private void review(ImportData parsed) {
        dialog.dismiss();
        data = parsed;
        step = Step.REVIEW;
        String counts = parsed.rows.size() + " eligible  ·  " + parsed.skipped + " skipped"
                + (parsed.expired > 0 ? "\n" + parsed.expired + " older than 90 days" : "");
        if (parsed.rows.isEmpty()) {
            finish(counts + "\nNo supported entries found");
            return;
        }
        dialog = new AlertDialog.Builder(activity).setTitle("Import " + kind.label.toLowerCase(
                java.util.Locale.ROOT) + "?")
                .setMessage(counts + "\n\nExisting entries or restricted data may be skipped. "
                        + "Only import files you trust.")
                .setPositiveButton("Import", (d, which) -> {
                    if (step != Step.REVIEW || !active()) return;
                    if (kind == ImportData.Kind.LOGINS) authenticate();
                    else begin();
                }).setNegativeButton("Cancel", (d, which) -> finish(null))
                .setOnCancelListener(d -> finish(null)).show();
        long request = generation;
        ui.postDelayed(() -> {
            if (request == generation && (step == Step.REVIEW || step == Step.UNLOCK)) {
                finish("Import expired. Choose the file again.");
            }
        }, 120000);
    }

    @SuppressWarnings("deprecation")
    private void authenticate() {
        KeyguardManager lock = activity.getSystemService(KeyguardManager.class);
        Intent confirm = lock == null || !lock.isDeviceSecure() ? null :
                lock.createConfirmDeviceCredentialIntent("Import passwords", "Verify your device lock");
        if (confirm == null) {
            finish("Set up an Android screen lock to import passwords");
            return;
        }
        step = Step.UNLOCK;
        start(confirm);
    }

    private void begin() {
        step = Step.WRITING;
        position = accepted = attempts = 0;
        dialog = new AlertDialog.Builder(activity).setTitle("Importing…")
                .setMessage("Checking the local browser profile").setCancelable(false).show();
        ui.post(this::write);
    }

    private void write() {
        if (step != Step.WRITING) return;
        if (!active()) { finish(null); return; }
        try {
            if (!target.ready(kind)) {
                if (++attempts < 50) ui.postDelayed(this::write, 100);
                else finish("Storage unavailable. Check settings or device policy. Accepted " + accepted);
                return;
            }
            attempts = 0;
            int count = data.rows.size();
            int end = Math.min(position + (kind == ImportData.Kind.HISTORY ? 200 : 20), count);
            accepted += target.write(kind, data.rows.subList(position, end));
            position = end;
            if (position < count) {
                dialog.setMessage(position + " of " + count);
                ui.postDelayed(this::write, 8);
                return;
            }
            int skipped = data.skipped + data.expired + count - accepted;
            String result = accepted + " accepted by Inzy  ·  " + skipped + " skipped";
            if (kind == ImportData.Kind.LOGINS) result += "\nCheck your logins, then delete the CSV.";
            finish(null);
            dialog = new AlertDialog.Builder(activity).setTitle("Import summary").setMessage(result)
                    .setPositiveButton("Done", null).show();
        } catch (RuntimeException failed) {
            finish("Import interrupted. Accepted " + accepted + " before interruption.");
        }
    }

    private void toast(String text) {
        if (active()) Toast.makeText(activity, text, Toast.LENGTH_LONG).show();
    }

    private void finish(String text) {
        generation++;
        ui.removeCallbacksAndMessages(null);
        if (dialog != null) dialog.dismiss();
        dialog = null;
        if (data != null) data.clear();
        data = null;
        target.close();
        if (step != Step.DESTROYED) step = Step.IDLE;
        if (text != null) toast(text);
    }

    public void destroy() {
        step = Step.DESTROYED;
        finish(null);
        worker.shutdownNow();
    }
}
