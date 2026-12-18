package org.chromium.chrome.browser.inzy;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;

import java.util.function.BooleanSupplier;

/** A local reminder for the foreground regular browser window. All calls run on the UI thread. */
public final class DefaultBrowserPrompt {
    private static final String USED = "default.active_ms";
    private static final String NEXT = "default.next_ask";
    private static final String NEVER = "default.never";

    private final Activity activity;
    private final BooleanSupplier regularTab;
    private final BooleanSupplier canInterrupt;
    private final SharedPreferences prefs;
    private final BrowserUsage usage = new BrowserUsage();
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable check = this::schedule;
    private AlertDialog dialog;
    private boolean tracking;
    private boolean suppressed;

    public DefaultBrowserPrompt(Activity activity, BooleanSupplier regularTab,
            BooleanSupplier canInterrupt) {
        this.activity = activity;
        this.regularTab = regularTab;
        this.canInterrupt = canInterrupt;
        prefs = InzySettings.profile(activity);
    }

    private boolean eligible() {
        return BrowserUsage.eligible(prefs.getBoolean(NEVER, false),
                prefs.getLong(NEXT, 0), System.currentTimeMillis());
    }

    private boolean anotherBrowser() {
        if (InzySettings.isDefaultBrowser(activity)) return false;
        // A role not held by Inzy may be unassigned. Don't prompt for the system chooser.
        Intent web = new Intent(Intent.ACTION_VIEW, Uri.parse("https://example.invalid/"))
                .addCategory(Intent.CATEGORY_BROWSABLE);
        try {
            ResolveInfo info = activity.getPackageManager().resolveActivity(
                    web, PackageManager.MATCH_DEFAULT_ONLY);
            if (info == null || info.activityInfo == null || info.match <= 0) return false;
            String name = info.activityInfo.packageName;
            return !"android".equals(name) && !activity.getPackageName().equals(name);
        } catch (SecurityException unavailable) {
            return false;
        }
    }

    private boolean active() {
        return !activity.isFinishing() && !activity.isDestroyed() && activity.hasWindowFocus()
                && regularTab.getAsBoolean();
    }

    public void interact() {
        if (suppressed) return;
        if (!active()) {
            if (tracking) pause();
            return;
        }
        if (!tracking) {
            if (!eligible() || !anotherBrowser()) {
                suppressed = true;
                return;
            }
            tracking = true;
            usage.interact(SystemClock.uptimeMillis());
            schedule();
        } else {
            usage.interact(SystemClock.uptimeMillis());
        }
    }

    private void schedule() {
        long delay = usage.delay(prefs.getLong(USED, 0), SystemClock.uptimeMillis());
        if (delay > 0 && active()) {
            handler.postDelayed(check, delay);
            return;
        }
        pause();
        if (delay != 0 || !active() || !canInterrupt.getAsBoolean()
                || !eligible() || !anotherBrowser()) return;
        // Back, outside-tap, cancellation of Android's chooser and "Not now" all snooze.
        prefs.edit().remove(USED).putLong(NEXT, System.currentTimeMillis() + BrowserUsage.SNOOZE)
                .apply();
        dialog = new AlertDialog.Builder(activity)
                .setTitle("Make Inzy your default browser?")
                .setMessage("Open web links from other apps in Inzy. You can change this in Android settings anytime.")
                .setPositiveButton("Set as default", (d, which) -> {
                    if (regularTab.getAsBoolean() && anotherBrowser()) {
                        InzySettings.requestDefaultBrowser(activity);
                    }
                })
                .setNegativeButton("Not now", null)
                .setNeutralButton("Don’t ask again", (d, which) ->
                        prefs.edit().putBoolean(NEVER, true).remove(NEXT).apply())
                .setOnDismissListener(d -> dialog = null)
                .show();
    }

    /** Window blur also happens when our own dialog opens. Stop timing but keep it visible. */
    public void pause() {
        handler.removeCallbacks(check);
        suppressed = false;
        if (!tracking) return;
        tracking = false;
        long total = usage.stop(prefs.getLong(USED, 0), SystemClock.uptimeMillis());
        prefs.edit().putLong(USED, total).apply();
    }

    public void hide() {
        pause();
        if (dialog != null) dialog.dismiss();
    }
}
