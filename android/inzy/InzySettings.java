package org.chromium.chrome.browser.inzy;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.KeyguardManager;
import android.app.role.RoleManager;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.widget.Toast;

/** User-initiated Android settings and web destinations. No account or credential access. */
public final class InzySettings {
    private static final String PROFILE = "inzy.profile";

    private InzySettings() {}

    public static SharedPreferences profile(Context context) {
        return context.getSharedPreferences(PROFILE, Context.MODE_PRIVATE);
    }

    static final String[] OPTIONS = {"cosmetic", "consent", "strict", "clean"};

    public static boolean quickClearEnabled(Context context) {
        return profile(context).getBoolean("quick_clear", false);
    }

    private static void quickClearSetting(Activity activity) {
        boolean enabled = quickClearEnabled(activity);
        new AlertDialog.Builder(activity).setTitle("One-tap clearing")
                .setMessage("Add “Delete last 15 minutes now” to the regular tab menu. "
                        + "One tap clears recent history, cookies, site data and cache and closes "
                        + "eligible tabs without asking again. It can sign you out. "
                        + "Bookmarks and saved passwords are kept.")
                .setPositiveButton(enabled ? "Remove shortcut" : "Enable shortcut",
                        (d, which) -> profile(activity).edit().putBoolean("quick_clear", !enabled).apply())
                .setNegativeButton("Cancel", null).show();
    }

    public static boolean protections(Activity activity, Runnable onApplied) {
        SharedPreferences prefs = profile(activity);
        String[] modes = {"Standard", "Strict · experimental local classifier", "Custom"};
        new AlertDialog.Builder(activity).setTitle("Privacy protections")
                .setItems(modes, (dialog, index) -> {
                    boolean[] values = {true, false, index == 1, true};
                    Runnable save = () -> {
                        SharedPreferences.Editor edit = prefs.edit();
                        for (int i = 0; i < OPTIONS.length; ++i) edit.putBoolean(OPTIONS[i], values[i]);
                        edit.apply();
                        onApplied.run();
                    };
                    if (index != 2) {
                        save.run();
                        return;
                    }
                    for (int i = 0; i < values.length; ++i) {
                        values[i] = prefs.getBoolean(OPTIONS[i], i == 0 || i == 3);
                    }
                    String[] labels = {"Hide known ad elements", "Hide some consent overlays",
                            "Classify ad slots locally", "Remove tracking parameters"};
                    new AlertDialog.Builder(activity).setTitle("Custom protection")
                            .setMultiChoiceItems(labels, values, (d, i, selected) -> values[i] = selected)
                            .setPositiveButton("Apply", (d, which) -> save.run())
                            .setNegativeButton("Cancel", null).show();
                }).setNeutralButton("One-tap clearing", (d, which) -> quickClearSetting(activity))
                .setNegativeButton("Cancel", null).show();
        return true;
    }

    private static boolean launch(Activity activity, Intent intent) {
        try {
            activity.startActivity(intent);
            return true;
        } catch (ActivityNotFoundException | SecurityException unavailable) {
            return false;
        }
    }

    public static boolean isDefaultBrowser(Activity activity) {
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                RoleManager roles = activity.getSystemService(RoleManager.class);
                if (roles != null && roles.isRoleAvailable(RoleManager.ROLE_BROWSER)) {
                    return roles.isRoleHeld(RoleManager.ROLE_BROWSER);
                }
            }
            Intent link = new Intent(Intent.ACTION_VIEW, Uri.parse("https://example.invalid/"))
                    .addCategory(Intent.CATEGORY_BROWSABLE);
            android.content.ComponentName handler = link.resolveActivity(activity.getPackageManager());
            return handler != null && activity.getPackageName().equals(handler.getPackageName());
        } catch (SecurityException unavailable) {
            return false;
        }
    }

    @SuppressWarnings("deprecation")
    public static boolean requestDefaultBrowser(Activity activity) {
        if (Build.VERSION.SDK_INT >= 29) {
            try {
                RoleManager roles = activity.getSystemService(RoleManager.class);
                if (roles != null && roles.isRoleAvailable(RoleManager.ROLE_BROWSER)
                        && !roles.isRoleHeld(RoleManager.ROLE_BROWSER)) {
                    // The role controller needs a calling activity to identify the browser.
                    activity.startActivityForResult(
                            roles.createRequestRoleIntent(RoleManager.ROLE_BROWSER), 0x49B2);
                    return true;
                }
            } catch (ActivityNotFoundException | SecurityException unavailable) {
                // Some managed devices only expose the system settings screen.
            }
        }
        if (!launch(activity, new Intent(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS))
                && !launch(activity, new Intent(Settings.ACTION_SETTINGS))) {
            Toast.makeText(activity, "Default app settings unavailable", Toast.LENGTH_LONG).show();
        }
        return true;
    }

    private static boolean web(Activity activity, String url) {
        Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(url))
                .setPackage(activity.getPackageName()).addCategory(Intent.CATEGORY_BROWSABLE);
        if (!launch(activity, intent)) {
            Toast.makeText(activity, "Unable to open this page", Toast.LENGTH_SHORT).show();
        }
        return true;
    }

    public static boolean passwords(Activity activity) {
        return web(activity, "https://passwords.google.com/");
    }

    public static boolean geminiSetting(Activity activity) {
        SharedPreferences prefs = profile(activity);
        boolean enabled = prefs.getBoolean("gemini", false);
        new AlertDialog.Builder(activity).setTitle("Ask Gemini shortcut")
                .setMessage("Open gemini.google.com from the menu in regular tabs. The shortcut "
                        + "does not send the page or your selection. Google receives a web request "
                        + "when you open the site.")
                .setPositiveButton(enabled ? "Remove shortcut" : "Add shortcut", (d, i) ->
                        prefs.edit().putBoolean("gemini", !enabled).apply())
                .setNegativeButton("Cancel", null).show();
        return true;
    }

    public static boolean gemini(Activity activity) {
        if (profile(activity).getBoolean("gemini", false)) {
            return web(activity, "https://gemini.google.com/app");
        }
        return true;
    }

    public static boolean providers(Activity activity, boolean google) {
        if (!google && Build.VERSION.SDK_INT >= 34
                && launch(activity, new Intent(Settings.ACTION_CREDENTIAL_PROVIDER))) {
            return true;
        }
        // Android requires a package URI. A non-provider package opens the full chooser.
        String target = google ? "com.google.android.gms" : activity.getPackageName();
        if (Build.VERSION.SDK_INT >= 26 && launch(activity, new Intent(
                Settings.ACTION_REQUEST_SET_AUTOFILL_SERVICE, Uri.fromParts("package", target, null)))) {
            return true;
        }
        if (!launch(activity, new Intent(Settings.ACTION_SECURITY_SETTINGS))) {
            Toast.makeText(activity, "Open Passwords and autofill in Android settings",
                    Toast.LENGTH_LONG).show();
        }
        return true;
    }

    public static boolean safety(Activity activity, boolean httpsOnly, String cookies) {
        SharedPreferences profile = profile(activity);
        KeyguardManager lock = activity.getSystemService(KeyguardManager.class);
        int scripts = 0;
        for (String key : profile.getAll().keySet()) {
            if (key.startsWith("script.")) scripts++;
        }
        String report = "Screen lock  ·  " + (lock != null && lock.isDeviceSecure() ? "Set" : "Check device")
                + "\nHTTPS-only mode  ·  " + state(httpsOnly)
                + "\nThird-party cookies  ·  " + cookies
                + "\nTracking link cleanup  ·  " + state(profile.getBoolean("clean", true))
                + "\nSites with scripts  ·  " + scripts
                + "\nOn-device DevTools  ·  " + state(profile.getBoolean("inspect", false))
                + "\n\nThis checks local settings only. It cannot detect leaked passwords or malware.";
        new AlertDialog.Builder(activity).setTitle("Safety check").setMessage(report)
                .setPositiveButton("Done", null).show();
        return true;
    }

    private static String state(boolean enabled) {
        return enabled ? "On" : "Off";
    }

    public static boolean help(Activity activity) {
        new AlertDialog.Builder(activity).setTitle("Help and feedback")
                .setMessage("Use the top bar to search or enter an address. Open Site controls "
                        + "to review permissions for the current page.\n\n"
                        + "Privacy and page tools includes video downloads, reader view and backups. "
                        + "Manage passwords in Settings → Autofill and passwords.\n\n"
                        + "To report a problem, share the app version and steps to reproduce. "
                        + "Remove private links, passwords and personal details first.")
                .setNegativeButton("Close", null)
                .setPositiveButton("Share feedback", (dialog, which) -> {
                    Intent share = new Intent(Intent.ACTION_SEND).setType("text/plain")
                            .putExtra(Intent.EXTRA_TEXT, "Inzy feedback\nVersion (Settings → About)\n"
                                    + "Steps to reproduce\nExpected result\nActual result\n");
                    if (!launch(activity, Intent.createChooser(share, "Share feedback"))) {
                        Toast.makeText(activity, "No sharing app available", Toast.LENGTH_SHORT).show();
                    }
                }).show();
        return true;
    }
}
