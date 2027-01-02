package org.chromium.chrome.browser.inzy;

import android.app.Activity;
import android.app.PictureInPictureParams;
import android.content.pm.PackageManager;
import android.content.Intent;
import android.net.Uri;
import android.view.Gravity;
import android.widget.Button;
import android.widget.FrameLayout;
import android.os.Bundle;
import android.view.WindowManager;
import android.widget.Toast;

import androidx.media3.common.MediaItem;
import androidx.media3.common.PlaybackException;
import androidx.media3.common.Player;
import androidx.media3.exoplayer.ExoPlayer;
import androidx.media3.exoplayer.source.ProgressiveMediaSource;
import androidx.media3.datasource.ContentDataSource;
import androidx.media3.ui.PlayerView;

/** The offline player only opens user-selected content provider documents. */
public final class PlayerActivity extends Activity {
    private ExoPlayer player;
    private String positionKey;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        Uri source = getIntent().getData();
        if (source == null || !"content".equals(source.getScheme())) {
            finish();
            return;
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (android.os.Build.VERSION.SDK_INT >= 30) {
            android.view.WindowInsetsController bars = getWindow().getInsetsController();
            if (bars != null) {
                bars.setSystemBarsBehavior(android.view.WindowInsetsController
                        .BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                bars.hide(android.view.WindowInsets.Type.systemBars());
            }
        }
        PlayerView view = new PlayerView(this);
        stopService(new Intent(this, AudioService.class));
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(0xFF0C0F14);
        root.addView(view);
        float density = getResources().getDisplayMetrics().density;
        Button listen = new Button(this);
        listen.setText("Background audio");
        listen.setAllCaps(false);
        listen.setTextColor(0xFFF5F5F5);
        listen.setTextSize(14f);
        listen.setMinHeight(Math.round(48 * density));
        listen.setMinimumHeight(Math.round(48 * density));
        int padH = Math.round(16 * density);
        listen.setPadding(padH, 0, padH, 0);
        android.graphics.drawable.GradientDrawable bg = new android.graphics.drawable.GradientDrawable();
        bg.setColor(0xFF2B3036);
        bg.setCornerRadius(10 * density);
        bg.setStroke(Math.round(density), 0x33FFFFFF);
        listen.setBackground(bg);
        listen.setOnClickListener(v -> {
            long position = player.getCurrentPosition();
            player.pause();
            try {
                startService(new Intent(this, AudioService.class).setAction("inzy.audio")
                        .setData(source).putExtra("position", position)
                        .putExtra("speed", player.getPlaybackParameters().speed));
                finish();
            } catch (RuntimeException error) {
                Toast.makeText(this, "Background playback unavailable", Toast.LENGTH_LONG).show();
            }
        });
        FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(-2, -2, Gravity.TOP | Gravity.END);
        int margin = Math.round(16 * density);
        params.setMargins(margin, margin, margin, margin);
        root.addView(listen, params);
        view.setControllerVisibilityListener((PlayerView.ControllerVisibilityListener)
                visibility -> listen.setVisibility(visibility));
        setContentView(root);
        positionKey = "position." + source;
        player = new ExoPlayer.Builder(this).build();
        player.setAudioAttributes(androidx.media3.common.AudioAttributes.DEFAULT, true);
        player.setHandleAudioBecomingNoisy(true);
        view.setPlayer(player);
        view.setShowSubtitleButton(true);
        player.addListener(new Player.Listener() {
            @Override public void onPlayerError(PlaybackException error) {
                Toast.makeText(PlayerActivity.this, "File unavailable or unsupported",
                        Toast.LENGTH_LONG).show();
                finish();
            }
        });
        player.setMediaSource(new ProgressiveMediaSource.Factory(
                () -> new ContentDataSource(getApplicationContext()))
                .createMediaSource(MediaItem.fromUri(source)));
        player.seekTo(getSharedPreferences("inzy.playback", MODE_PRIVATE).getLong(positionKey, 0));
        player.prepare();
        player.play();
    }

    @Override protected void onUserLeaveHint() {
        super.onUserLeaveHint();
        if (player != null && player.isPlaying() && !isFinishing()
                && getPackageManager().hasSystemFeature(PackageManager.FEATURE_PICTURE_IN_PICTURE)) {
            try { enterPictureInPictureMode(new PictureInPictureParams.Builder().build()); }
            catch (IllegalStateException ignored) {}
        }
    }

    @Override protected void onStop() {
        if (player != null) {
            getSharedPreferences("inzy.playback", MODE_PRIVATE).edit().putLong(positionKey,
                    player.getPlaybackState() == Player.STATE_ENDED ? 0 : player.getCurrentPosition()).apply();
            player.pause();
        }
        super.onStop();
    }

    @Override protected void onDestroy() {
        if (player != null) player.release();
        super.onDestroy();
    }
}
