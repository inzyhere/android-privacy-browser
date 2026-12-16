package org.chromium.chrome.browser.inzy;

import android.content.Intent;
import android.net.Uri;

import androidx.media3.common.AudioAttributes;
import androidx.media3.common.C;
import androidx.media3.common.MediaItem;
import androidx.media3.common.PlaybackException;
import androidx.media3.common.Player;
import androidx.media3.datasource.ContentDataSource;
import androidx.media3.exoplayer.ExoPlayer;
import androidx.media3.exoplayer.source.ProgressiveMediaSource;
import androidx.media3.session.MediaSession;
import androidx.media3.session.MediaSessionService;

/** Explicit audio handoff for local videos. Media3 owns the media controls and notification. */
public final class AudioService extends MediaSessionService {
    private ExoPlayer player;
    private MediaSession session;
    private Uri source;

    @Override public void onCreate() {
        super.onCreate();
        player = new ExoPlayer.Builder(this).build();
        player.setAudioAttributes(AudioAttributes.DEFAULT, true);
        player.setHandleAudioBecomingNoisy(true);
        player.setTrackSelectionParameters(player.getTrackSelectionParameters().buildUpon()
                .setTrackTypeDisabled(C.TRACK_TYPE_VIDEO, true).build());
        player.addListener(new Player.Listener() {
            @Override public void onPlayerError(PlaybackException error) { stopSelf(); }
            @Override public void onPlaybackStateChanged(int state) {
                if (state == Player.STATE_ENDED) stopSelf();
            }
        });
        session = new MediaSession.Builder(this, player).build();
        addSession(session);
    }

    @Override public MediaSession onGetSession(MediaSession.ControllerInfo controller) {
        return controller.getUid() == android.os.Process.myUid()
                ? session : null;
    }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if (intent == null || !"inzy.audio".equals(intent.getAction())) {
            return super.onStartCommand(intent, flags, id);
        }
        Uri uri = intent.getData();
        if (uri == null || !"content".equals(uri.getScheme())) {
            stopSelf();
            return START_NOT_STICKY;
        }
        source = uri;
        player.setMediaSource(new ProgressiveMediaSource.Factory(
                () -> new ContentDataSource(getApplicationContext()))
                .createMediaSource(MediaItem.fromUri(uri)));
        player.seekTo(intent.getLongExtra("position", 0));
        player.setPlaybackSpeed(intent.getFloatExtra("speed", 1f));
        player.prepare();
        player.play();
        return START_NOT_STICKY;
    }

    @Override public void onTaskRemoved(Intent rootIntent) {
        if (!player.isPlaying()) stopSelf();
    }

    @Override public void onDestroy() {
        if (source != null) {
            getSharedPreferences("inzy.playback", MODE_PRIVATE).edit().putLong("position." + source,
                    player.getPlaybackState() == Player.STATE_ENDED ? 0 : player.getCurrentPosition()).apply();
        }
        session.release();
        player.release();
        super.onDestroy();
    }
}
