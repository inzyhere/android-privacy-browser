package org.chromium.chrome.browser.inzy;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.ImageDecoder;
import android.net.Uri;
import android.os.Build;
import android.provider.MediaStore;
import android.text.InputFilter;
import android.text.InputType;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.function.Consumer;

/** Search actions owned by a single regular new-tab page. Never read the current page. */
public final class SearchActions {
    public interface Host {
        boolean current();
        boolean aiAllowed();
        boolean lensAllowed();
        boolean voice();
        boolean pick(Intent intent, Consumer<Uri> result);
        void navigate(String url);
        void post(String url, String contentType, byte[] body);
    }

    private static final ExecutorService IMAGES = Executors.newSingleThreadExecutor();
    private final Activity activity;
    private final Host host;
    private AlertDialog dialog;
    private Future<?> pending;
    private boolean destroyed;

    public SearchActions(Activity activity, Host host) {
        this.activity = activity;
        this.host = host;
    }

    private boolean active() {
        return !destroyed && !activity.isFinishing() && !activity.isDestroyed() && host.current();
    }

    private void message(String text) {
        if (active()) Toast.makeText(activity, text, Toast.LENGTH_LONG).show();
    }

    public void destroy() {
        destroyed = true;
        if (pending != null) pending.cancel(true);
        if (dialog != null) dialog.dismiss();
    }

    private boolean ready() {
        if (!active() || dialog != null) return false;
        if (pending == null) return true;
        message("Preparing image…");
        return false;
    }

    public void voice() {
        if (ready() && !host.voice()) {
            message("Voice search unavailable. Check microphone access and your speech service.");
        }
    }

    public void gemini() {
        if (ready() && host.aiAllowed()) host.navigate(SearchRequest.GEMINI);
    }

    public void aiMode() {
        if (!ready() || !host.aiAllowed()) return;
        EditText input = new EditText(activity);
        input.setHint("Ask a question");
        input.setSingleLine();
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        input.setImeOptions(EditorInfo.IME_ACTION_SEARCH | EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING);
        input.setFilters(new InputFilter[] {new InputFilter.LengthFilter(SearchRequest.MAX_QUERY)});
        float density = activity.getResources().getDisplayMetrics().density;
        input.setMinHeight(Math.round(48 * density));
        int inset = Math.round(16 * density);
        AlertDialog prompt = new AlertDialog.Builder(activity)
                .setTitle("Google AI Mode")
                .setMessage("Your question goes to Google when you search.")
                .setPositiveButton("Search", null)
                .setNegativeButton("Cancel", null).create();
        prompt.setView(input, inset, Math.round(8 * density), inset, 0);
        prompt.setOnDismissListener(d -> dialog = null);
        dialog = prompt;
        input.requestFocus();
        prompt.getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE);
        prompt.show();
        prompt.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String question = input.getText().toString().trim();
            if (question.isEmpty()) {
                input.setError("Enter a question");
                return;
            }
            prompt.dismiss();
            if (active() && host.aiAllowed()) host.navigate(SearchRequest.aiMode(question));
        });
        input.setOnEditorActionListener((v, action, key) -> {
            if (action != EditorInfo.IME_ACTION_SEARCH) return false;
            prompt.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
            return true;
        });
    }

    public void lens() {
        if (!ready() || !host.lensAllowed()) return;
        if (Build.VERSION.SDK_INT >= 33
                && pick(new Intent(MediaStore.ACTION_PICK_IMAGES).setType("image/*"))) return;
        if (!pick(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType("image/*"))) message("No image picker available");
    }

    private boolean pick(Intent intent) {
        try {
            return host.pick(intent, this::prepare);
        } catch (ActivityNotFoundException | SecurityException unavailable) {
            return false;
        }
    }

    private void prepare(Uri uri) {
        if (!active() || !host.lensAllowed() || pending != null) return;
        if (!"content".equals(uri.getScheme())) {
            message("Choose a photo from the Android picker");
            return;
        }
        pending = IMAGES.submit(() -> {
            try {
                Bitmap image = decode(uri);
                // Never upload the source bytes. Re-encoding drops original EXIF, GPS and filename.
                ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                if (!image.compress(Bitmap.CompressFormat.JPEG, 88, bytes)) {
                    throw new IOException("JPEG conversion failed");
                }
                SearchRequest.Lens request = new SearchRequest.Lens(
                        bytes.toByteArray(), image.getWidth(), image.getHeight());
                activity.runOnUiThread(() -> {
                    pending = null;
                    if (ready() && host.lensAllowed()) preview(image, request);
                });
            } catch (IOException | RuntimeException invalid) {
                activity.runOnUiThread(() -> {
                    pending = null;
                    message("Choose a readable image up to 20 MB");
                });
            }
        });
    }

    private Bitmap decode(Uri uri) throws IOException {
        byte[] bytes;
        try (InputStream stream = activity.getContentResolver().openInputStream(uri)) {
            if (stream == null) throw new IOException("Missing image");
            bytes = SearchRequest.readImage(stream);
        }
        return ImageDecoder.decodeBitmap(ImageDecoder.createSource(ByteBuffer.wrap(bytes)),
                (decoder, info, source) -> {
                    int width = info.getSize().getWidth();
                    int height = info.getSize().getHeight();
                    int edge = Math.max(width, height);
                    if (edge > 32768 || (long) width * height > 100_000_000) {
                        throw new IllegalArgumentException("Image dimensions too large");
                    }
                    decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
                    if (edge > SearchRequest.MAX_EDGE) {
                        decoder.setTargetSize(Math.max(1, width * SearchRequest.MAX_EDGE / edge),
                                Math.max(1, height * SearchRequest.MAX_EDGE / edge));
                    }
                });
    }

    private void preview(Bitmap image, SearchRequest.Lens request) {
        ImageView preview = new ImageView(activity);
        preview.setAdjustViewBounds(true);
        preview.setMaxHeight(activity.getResources().getDisplayMetrics().heightPixels / 3);
        preview.setImageBitmap(image);
        preview.setContentDescription("Selected image");
        dialog = new AlertDialog.Builder(activity)
                .setTitle("Search with Google Lens?")
                .setMessage("Google will receive a copy of this photo without its original metadata.")
                .setView(preview)
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Search", (d, which) -> {
                    if (active() && host.lensAllowed()) {
                        host.post(request.url, request.contentType, request.body);
                    }
                }).setOnDismissListener(d -> dialog = null).show();
    }
}
