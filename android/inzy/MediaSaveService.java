package org.chromium.chrome.browser.inzy;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.net.Uri;
import android.os.Handler;
import android.os.IBinder;
import android.provider.DocumentsContract;
import android.widget.Toast;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.URI;
import java.nio.file.Files;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Up to two user-initiated transfers. No URLs or page titles in notifications. */
public final class MediaSaveService extends Service {
    private static final String CHANNEL = "inzy_media_downloads";
    private static final int ID = 73921;
    private final Transfers transfers = new Transfers();
    private final ExecutorService workers = Executors.newFixedThreadPool(2);
    private final Handler main = new Handler(android.os.Looper.getMainLooper());
    private boolean destroyed;

    @Override public IBinder onBind(Intent intent) { return null; }

    private Notification status() {
        Notification.Builder builder = new Notification.Builder(this, CHANNEL)
                .setOngoing(true).setOnlyAlertOnce(true)
                .setSmallIcon(android.R.drawable.stat_sys_download);
        int sum = 0;
        StringBuilder details = new StringBuilder();
        for (Transfers.Job job : transfers.active.values()) {
            if (details.length() > 0) details.append("  ·  ");
            String label = "#" + job.id;
            details.append(label).append(job.cancelled.get() ? " cancelling" : " " + job.progress + "%");
            sum += job.progress;
            Intent stop = new Intent(this, MediaSaveService.class)
                    .setAction("cancel").putExtra("id", job.id);
            PendingIntent action = PendingIntent.getService(this, job.id, stop, PendingIntent.FLAG_IMMUTABLE);
            builder.addAction(new Notification.Action.Builder(null, "Cancel " + label, action).build());
        }
        int count = transfers.active.size();
        return builder.setContentTitle(count == 1 ? "Saving video" : "Saving two videos")
                .setContentText(details).setProgress(100 * count, sum, sum == 0).build();
    }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if (intent == null || "cancel".equals(intent.getAction())) {
            if (intent != null) transfers.cancel(intent.getIntExtra("id", -1));
            if (transfers.active.isEmpty()) stopSelf(id);
            else startForeground(ID, status());
            return START_NOT_STICKY;
        }
        String document = intent.getBooleanExtra("folder", false) ? null : intent.getDataString();
        Transfers.Job job = transfers.start(id, document);
        if (job == null) {
            Toast.makeText(this, "Two downloads are active or the file is already in use",
                    Toast.LENGTH_SHORT).show();
            return START_NOT_STICKY;
        }
        NotificationManager manager = getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(CHANNEL, "Video downloads",
                NotificationManager.IMPORTANCE_LOW));
        startForeground(ID, status());
        workers.execute(() -> download(intent, job, manager));
        return START_NOT_STICKY;
    }

    private void download(Intent intent, Transfers.Job job, NotificationManager manager) {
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
            MediaFetch.Progress progress = percent -> main.post(() -> {
                if (destroyed || transfers.active.get(job.id) != job || job.cancelled.get()) return;
                long now = android.os.SystemClock.elapsedRealtime();
                if (now - job.lastUpdate < 500) return;
                job.lastUpdate = now;
                job.progress = Math.min(99, percent);
                manager.notify(ID, status());
            });
            if (stream) Remux.download(source, dir, output, job.cancelled, progress);
            else MediaFetch.save(source, output, job.cancelled, progress);
            validate(output);
            if (job.cancelled.get()) throw new IOException();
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
                    if (job.cancelled.get()) throw new IOException();
                    out.write(buf, 0, n);
                }
            }
            success = true;
        } catch (Exception failed) {
            if (created && target != null) {
                try { DocumentsContract.deleteDocument(getContentResolver(), target); }
                catch (Exception ignored) {}
            }
        } finally {
            if (dir != null) {
                File[] files = dir.listFiles();
                if (files != null) for (File file : files) file.delete();
                dir.delete();
            }
            final String message = success ? "Video saved" : job.cancelled.get()
                    ? "Download cancelled" : "Can’t save this video. Check the format, link and folder.";
            main.post(() -> {
                if (destroyed) return;
                transfers.active.remove(job.id);
                Toast.makeText(this, message, Toast.LENGTH_LONG).show();
                if (transfers.active.isEmpty()) {
                    stopForeground(STOP_FOREGROUND_REMOVE);
                    stopSelf();
                } else {
                    manager.notify(ID, status());
                }
            });
        }
    }

    private static void validate(File file) throws IOException {
        try (java.io.DataInputStream in = new java.io.DataInputStream(new FileInputStream(file))) {
            int header = in.readInt();
            if (header != 0x1a45dfa3 && in.readInt() != 0x66747970) throw new IOException("Not video");
        }
    }

    @Override public void onTimeout(int startId, int foregroundServiceType) {
        transfers.cancelAll();
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }

    @Override public void onDestroy() {
        destroyed = true;
        transfers.cancelAll();
        workers.shutdownNow();
        super.onDestroy();
    }
}
