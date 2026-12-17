package org.chromium.chrome.browser.inzy;

import android.media.MediaCodec;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.media.MediaMuxer;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.net.URI;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/** Assemble one continuous, unencrypted AVC/AAC rendition without transcoding. */
final class Remux {
    static void download(URI url, File dir, File output, AtomicBoolean cancel,
            MediaFetch.Progress progress) throws Exception {
        Hls list = MediaFetch.playlist(url);
        if (list.segments.isEmpty()) throw new IOException("Select a rendition");
        if (list.init != null) list.segments.add(0, list.init);
        String origin = Navigation.origin(url.toString());
        for (URI part : list.segments) {
            if (!origin.equals(Navigation.origin(part.toString()))) {
                throw new IOException("Cross-origin segments");
            }
        }
        File stream = new File(dir, "stream");
        ExecutorService pool = Executors.newFixedThreadPool(3);
        AtomicBoolean stopping = new AtomicBoolean(false);
        try (FileOutputStream out = new FileOutputStream(stream)) {
            for (int i = 0; i < list.segments.size(); i += 3) {
                if (cancel.get()) throw new IOException("Cancelled");
                List<Future<File>> batch = new ArrayList<>();
                for (int j = i; j < Math.min(i + 3, list.segments.size()); j++) {
                    URI part = list.segments.get(j);
                    File file = new File(dir, "piece" + j);
                    batch.add(pool.submit(() -> {
                        if (stopping.get()) throw new IOException("Stopped");
                        MediaFetch.save(part, file, cancel, percent -> {});
                        return file;
                    }));
                }
                for (Future<File> task : batch) {
                    File piece = task.get();
                    Files.copy(piece.toPath(), out);
                    Files.delete(piece.toPath());
                }
                progress.update((i + batch.size()) * 85 / list.segments.size());
            }
        } finally {
            stopping.set(true);
            pool.shutdownNow();
            pool.awaitTermination(35, TimeUnit.SECONDS);
        }
        mux(stream, output, cancel);
    }

    private static void mux(File input, File output, AtomicBoolean cancel) throws IOException {
        MediaExtractor reader = new MediaExtractor();
        try {
            reader.setDataSource(input.getPath());
            MediaMuxer writer = new MediaMuxer(output.getPath(), MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
            try {
                int[] tracks = new int[reader.getTrackCount()];
                boolean video = false, audio = false;
                for (int i = 0; i < tracks.length; i++) {
                    MediaFormat format = reader.getTrackFormat(i);
                    String mime = format.getString(MediaFormat.KEY_MIME);
                    if ("video/avc".equals(mime) && !video) video = true;
                    else if ("audio/mp4a-latm".equals(mime) && !audio) audio = true;
                    else if (mime != null && mime.startsWith("application/")) continue;
                    else throw new IOException("Unsupported codec or extra track");
                    tracks[i] = writer.addTrack(format);
                    reader.selectTrack(i);
                }
                if (!video || reader.getSampleTime() < 0) throw new IOException("No AVC samples");
                writer.start();
                ByteBuffer buf = ByteBuffer.allocateDirect(8 * 1024 * 1024);
                MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
                long start = reader.getSampleTime();
                do {
                    int source = reader.getSampleTrackIndex();
                    int flags = reader.getSampleFlags();
                    if (cancel.get() || source < 0 || (flags & MediaExtractor.SAMPLE_FLAG_ENCRYPTED) != 0) {
                        throw new IOException("Cancelled or protected");
                    }
                    buf.clear();
                    int size = reader.readSampleData(buf, 0);
                    if (size <= 0) throw new IOException("Bad sample");
                    info.set(0, size, Math.max(0, reader.getSampleTime() - start),
                            (flags & MediaExtractor.SAMPLE_FLAG_SYNC) != 0
                                    ? MediaCodec.BUFFER_FLAG_KEY_FRAME : 0);
                    writer.writeSampleData(tracks[source], buf, info);
                } while (reader.advance());
                writer.stop();
            } finally {
                writer.release();
            }
        } finally {
            reader.release();
        }
    }
}
