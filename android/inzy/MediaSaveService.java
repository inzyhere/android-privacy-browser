package org.chromium.chrome.browser.inzy;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.net.Uri;
import android.os.IBinder;
import android.provider.DocumentsContract;
import android.widget.Toast;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.URI;
import java.nio.file.Files;
import java.util.concurrent.atomic.AtomicBoolean;

/** One user-initiated transfer at a time. The destination is chosen with the system picker. */
public final class MediaSaveService extends Service {
    private static final String CHANNEL = "inzy_media_downloads";
    private static final int ID = 73921;
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private boolean busy;
    private long lastProgress;

    @Override public IBinder onBind(Intent intent) { return null; }

    private Notification status(int progress) {
        PendingIntent stop = PendingIntent.getService(this, 0,
                new Intent(this, MediaSaveService.class).setAction("cancel"), PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(this, CHANNEL)
                .setContentTitle("Saving video")
                .setOngoing(true).setOnlyAlertOnce(true)
                .setSmallIcon(android.R.drawable.stat_sys_download)
                .setProgress(100, progress, progress == 0)
                .addAction(new Notification.Action.Builder(null, "Cancel", stop).build())
                .build();
    }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if (intent == null || "cancel".equals(intent.getAction())) {
            cancelled.set(true);
            if (!busy) stopSelf();
            return START_NOT_STICKY;
        }
        if (busy) {
            Toast.makeText(this, "A download is already in progress", Toast.LENGTH_SHORT).show();
            return START_NOT_STICKY;
        }
        busy = true;
        cancelled.set(false);
        NotificationManager manager = getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(CHANNEL, "Video downloads",
                NotificationManager.IMPORTANCE_LOW));
        startForeground(ID, status(0));
        new Thread(() -> {
            Uri target = intent.getData();
            boolean created = false;
            File dir = null;
            boolean success = false;
            try {
                URI source = URI.create(intent.getStringExtra("source"));
                boolean stream = intent.getBooleanExtra("hls", false);
                if (target == null || !"content".equals(target.getScheme())) throw new IOException();
                dir = Files.createTempDirectory(getCacheDir().toPath(), "inzy-video-").toFile();
                File output = new File(dir, "download");
                MediaFetch.Progress progress = percent -> {
                    long now = android.os.SystemClock.elapsedRealtime();
                    if (now - lastProgress < 500) return;
                    lastProgress = now;
                    manager.notify(ID, status(percent));
                };
                if (stream) Remux.download(source, dir, output, cancelled, progress);
                else MediaFetch.save(source, output, cancelled, progress);
                validate(output);
                if (cancelled.get()) throw new IOException();
                if (intent.getBooleanExtra("folder", false)) {
                    Uri parent = DocumentsContract.buildDocumentUriUsingTree(
                            target, DocumentsContract.getTreeDocumentId(target));
                    target = DocumentsContract.createDocument(getContentResolver(), parent,
                            intent.getStringExtra("mime"), intent.getStringExtra("name"));
                    if (target == null) throw new IOException();
                    created = true;
                }
                try (OutputStream out = getContentResolver().openOutputStream(target, "wt");
                        FileInputStream in = new FileInputStream(output)) {
                    if (out == null) throw new IOException();
                    byte[] buf = new byte[65536];
                    for (int n; (n = in.read(buf)) != -1;) {
                        if (cancelled.get()) throw new IOException();
                        out.write(buf, 0, n);
                    }
                }
                success = true;
            } catch (Exception failed) {
                if (created) {
                    try { DocumentsContract.deleteDocument(getContentResolver(), target); }
                    catch (Exception ignored) {}
                }
            } finally {
                if (dir != null) {
                    File[] files = dir.listFiles();
                    if (files != null) for (File file : files) file.delete();
                    dir.delete();
                }
                final String message = success ? "Video saved" : cancelled.get()
                        ? "Download cancelled" : "Can’t save this video. Check the format, link and folder.";
                new android.os.Handler(getMainLooper()).post(() -> {
                    Toast.makeText(this, message, Toast.LENGTH_LONG).show();
                    busy = false;
                    stopForeground(STOP_FOREGROUND_REMOVE);
                    stopSelf();
                });
            }
        }, "Inzy download").start();
        return START_NOT_STICKY;
    }

    private static void validate(File file) throws IOException {
        try (java.io.DataInputStream in = new java.io.DataInputStream(new FileInputStream(file))) {
            int header = in.readInt();
            if (header != 0x1a45dfa3 && in.readInt() != 0x66747970) throw new IOException("Not video");
        }
    }

    @Override public void onDestroy() {
        cancelled.set(true);
        super.onDestroy();
    }
}
