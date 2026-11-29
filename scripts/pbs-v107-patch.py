from pathlib import Path
import re

ROOT = Path("launcher/app/src/main")
JAVA = ROOT / "java/com/gathin/tvhome"

gallery = r'''package com.gathin.tvhome;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.graphics.drawable.ColorDrawable;
import android.media.MediaMetadataRetriever;
import android.net.Uri;
import android.util.LruCache;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.widget.BaseAdapter;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.GridView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import android.widget.VideoView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

final class PbsWallpaperCenter {
    private static final String ROTATION = "pbs_wallpaper_rotation";
    private static final String PIXABAY_KEY = "pbs_wallpaper_pixabay_api_key";
    private static final long MAX_IMAGE = 30L * 1024 * 1024;
    private static final long MAX_VIDEO = 80L * 1024 * 1024;
    private static final int GRID_COLUMNS = 4;
    private static final ExecutorService THUMB_WORKERS = Executors.newFixedThreadPool(3);
    private static final LruCache<String, Bitmap> THUMB_MEMORY = new LruCache<String, Bitmap>(12 * 1024) {
        @Override protected int sizeOf(String key, Bitmap value) {
            return Math.max(1, value.getByteCount() / 1024);
        }
    };

    private static final class Result {
        final String title, url, thumbnailUrl, previewUrl, attribution, source;
        final boolean video, none;
        final File localFile;
        Result(String title, String url, String thumbnailUrl, String previewUrl,
               String attribution, String source, boolean video, File localFile, boolean none) {
            this.title = title; this.url = url; this.thumbnailUrl = thumbnailUrl;
            this.previewUrl = previewUrl; this.attribution = attribution; this.source = source;
            this.video = video; this.localFile = localFile; this.none = none;
        }
        static Result local(File f) {
            boolean v = f.getName().toLowerCase(Locale.ROOT).endsWith(".mp4");
            return new Result(f.getName(), "", "", "", licenseNote(f), "Tersimpan di TV",
                    v, f, false);
        }
        static Result noWallpaper() {
            return new Result("Tanpa wallpaper", "", "", "", "", "PBS", false, null, true);
        }
    }

    private PbsWallpaperCenter() {}

    private static File directory(Context c) {
        File d = new File(c.getFilesDir(), "pbs-wallpapers");
        if (!d.isDirectory() && !d.mkdirs()) return null;
        return d;
    }

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(Config.SETTINGS_NAME, Context.MODE_PRIVATE);
    }

    private static int dp(Context c, float value) {
        return Math.round(value * c.getResources().getDisplayMetrics().density);
    }

    static void show(Activity a, Runnable changed) {
        boolean rotation = prefs(a).getBoolean(ROTATION, false);
        String[] actions = {
                "Galeri wallpaper gambar · Wikimedia Commons",
                "Galeri Live Wallpaper video · Pixabay",
                "Atur API key Pixabay",
                "Impor URL HTTPS (gambar / MP4)",
                "Galeri wallpaper tersimpan",
                "Rotasi otomatis PBS: " + (rotation ? "Aktif" : "Mati"),
                "Matikan wallpaper",
                "Ikuti wallpaper tema"
        };
        new AlertDialog.Builder(a).setTitle("PBS Visual Wallpaper Gallery")
                .setItems(actions, (d, which) -> {
                    if (which == 0) searchDialog(a, false, changed);
                    else if (which == 1) {
                        if (pixabayKey(a).isEmpty()) apiKeyDialog(a, true, changed);
                        else searchDialog(a, true, changed);
                    } else if (which == 2) apiKeyDialog(a, false, changed);
                    else if (which == 3) urlDialog(a, changed);
                    else if (which == 4) selectSaved(a, changed);
                    else if (which == 5) toggleRotation(a, changed);
                    else if (which == 6) {
                        prefs(a).edit().putString(Config.WALLPAPER_CHOICE_KEY, "none")
                                .putBoolean(ROTATION, false).apply();
                        changed.run();
                    } else {
                        prefs(a).edit().remove(Config.WALLPAPER_CHOICE_KEY)
                                .putBoolean(ROTATION, false).apply();
                        changed.run();
                    }
                }).setNegativeButton("Tutup", null).show();
    }

    private static String pixabayKey(Context c) {
        return prefs(c).getString(PIXABAY_KEY, "").trim();
    }

    private static void apiKeyDialog(Activity a, boolean continueSearch, Runnable changed) {
        EditText input = new EditText(a);
        input.setSingleLine(true);
        input.setInputType(129);
        input.setHint("Masukkan Pixabay API key");
        input.setText(pixabayKey(a));
        new AlertDialog.Builder(a).setTitle("Pixabay API key")
                .setMessage("Buat API key gratis melalui pixabay.com/api/docs. Key disimpan lokal di TV dan tidak ditanam di APK.")
                .setView(input)
                .setPositiveButton("Simpan", (d, w) -> {
                    String key = input.getText().toString().trim();
                    if (key.length() < 8 || key.contains(" ")) {
                        Toast.makeText(a, "API key tidak valid.", Toast.LENGTH_LONG).show();
                        return;
                    }
                    prefs(a).edit().putString(PIXABAY_KEY, key).apply();
                    Toast.makeText(a, "Pixabay API key tersimpan di perangkat.", Toast.LENGTH_LONG).show();
                    if (continueSearch) searchDialog(a, true, changed);
                }).setNeutralButton("Hapus key", (d, w) ->
                        prefs(a).edit().remove(PIXABAY_KEY).apply())
                .setNegativeButton("Batal", null).show();
    }

    private static void searchDialog(Activity a, boolean videos, Runnable changed) {
        EditText query = new EditText(a);
        query.setSingleLine(true);
        query.setHint(videos ? "Contoh: ocean, waterfall, space, mosque" :
                "Contoh: nature, mountain, ocean, mosque");
        new AlertDialog.Builder(a).setTitle(videos ? "Cari Live Wallpaper" : "Cari wallpaper gambar")
                .setMessage(videos ? "Sumber: Pixabay Videos. Thumbnail ditampilkan sebelum video diunduh." :
                        "Sumber: Wikimedia Commons. Lisensi dan atribusi ditampilkan pada setiap hasil.")
                .setView(query)
                .setPositiveButton("Cari", (d, w) -> {
                    String q = query.getText().toString().trim();
                    if (q.isEmpty()) return;
                    if (videos) searchPixabay(a, q, changed);
                    else searchCommons(a, q, changed);
                }).setNegativeButton("Batal", null).show();
    }

    private static void searchCommons(Activity a, String query, Runnable changed) {
        Toast.makeText(a, "Mencari wallpaper...", Toast.LENGTH_SHORT).show();
        THUMB_WORKERS.execute(() -> {
            try {
                List<Result> results = commonsSearch(query);
                a.runOnUiThread(() -> {
                    if (a.isFinishing() || a.isDestroyed()) return;
                    showGallery(a, "Wallpaper gambar · Wikimedia Commons", results, changed);
                });
            } catch (Exception e) {
                a.runOnUiThread(() -> {
                    if (!a.isFinishing() && !a.isDestroyed())
                        Toast.makeText(a, "Pencarian gagal: " + shortError(e), Toast.LENGTH_LONG).show();
                });
            }
        });
    }

    private static List<Result> commonsSearch(String query) throws Exception {
        String q = URLEncoder.encode(query + " filetype:bitmap", "UTF-8");
        String endpoint = "https://commons.wikimedia.org/w/api.php?action=query&generator=search"
                + "&gsrsearch=" + q + "&gsrnamespace=6&gsrlimit=20&prop=imageinfo"
                + "&iiprop=url%7Cextmetadata&iiurlwidth=1280&format=json";
        JSONObject root = new JSONObject(getText(endpoint, 4 * 1024 * 1024));
        JSONObject queryObject = root.optJSONObject("query");
        JSONObject pages = queryObject == null ? null : queryObject.optJSONObject("pages");
        List<Result> out = new ArrayList<>();
        if (pages == null) return out;
        Iterator<String> keys = pages.keys();
        while (keys.hasNext()) {
            JSONObject page = pages.optJSONObject(keys.next());
            if (page == null) continue;
            JSONArray info = page.optJSONArray("imageinfo");
            JSONObject image = info == null ? null : info.optJSONObject(0);
            if (image == null) continue;
            String thumb = image.optString("thumburl", image.optString("url", ""));
            String url = image.optString("thumburl", image.optString("url", ""));
            if (!thumb.startsWith("https://") || !url.startsWith("https://")) continue;
            JSONObject meta = image.optJSONObject("extmetadata");
            String license = meta == null ? "Lisensi lihat halaman sumber"
                    : clean(meta.optJSONObject("LicenseShortName") == null ? ""
                    : meta.optJSONObject("LicenseShortName").optString("value", ""));
            String artist = meta == null ? "" : clean(meta.optJSONObject("Artist") == null ? ""
                    : meta.optJSONObject("Artist").optString("value", ""));
            String title = clean(page.optString("title", "Wallpaper").replaceFirst("^File:", ""));
            String pageUrl = image.optString("descriptionurl",
                    "https://commons.wikimedia.org/wiki/File:" + title.replace(' ', '_'));
            String attribution = "Wikimedia Commons · " + license + (artist.isEmpty() ? "" : " · " + artist)
                    + "\n" + pageUrl;
            out.add(new Result(title, url, thumb, "", attribution, "Wikimedia Commons", false, null, false));
        }
        return out;
    }

    private static void searchPixabay(Activity a, String query, Runnable changed) {
        String key = pixabayKey(a);
        if (key.isEmpty()) {
            apiKeyDialog(a, true, changed);
            return;
        }
        Toast.makeText(a, "Mencari Live Wallpaper Pixabay...", Toast.LENGTH_SHORT).show();
        THUMB_WORKERS.execute(() -> {
            try {
                List<Result> results = pixabayVideoSearch(a, query, key);
                a.runOnUiThread(() -> {
                    if (a.isFinishing() || a.isDestroyed()) return;
                    showGallery(a, "Live Wallpaper · Pixabay", results, changed);
                });
            } catch (Exception e) {
                a.runOnUiThread(() -> {
                    if (!a.isFinishing() && !a.isDestroyed())
                        Toast.makeText(a, "Pixabay gagal: " + shortError(e), Toast.LENGTH_LONG).show();
                });
            }
        });
    }

    private static List<Result> pixabayVideoSearch(Context context, String query, String key) throws Exception {
        String q = URLEncoder.encode(query, "UTF-8");
        String k = URLEncoder.encode(key, "UTF-8");
        String endpoint = "https://pixabay.com/api/videos/?key=" + k + "&q=" + q
                + "&safesearch=true&video_type=film&per_page=20&order=popular";
        JSONObject root = new JSONObject(cachedPixabayResponse(context, endpoint));
        JSONArray hits = root.optJSONArray("hits");
        List<Result> out = new ArrayList<>();
        if (hits == null) return out;
        for (int i = 0; i < hits.length(); i++) {
            JSONObject hit = hits.optJSONObject(i);
            if (hit == null) continue;
            JSONObject renditions = hit.optJSONObject("videos");
            if (renditions == null) continue;
            JSONObject medium = renditions.optJSONObject("medium");
            JSONObject small = renditions.optJSONObject("small");
            if (medium == null) medium = small;
            if (medium == null) continue;
            long mediumSize = medium.optLong("size", 0);
            if (mediumSize > MAX_VIDEO && small != null) medium = small;
            String videoUrl = medium.optString("url", "");
            String previewUrl = small == null ? videoUrl : small.optString("url", videoUrl);
            String thumb = medium.optString("thumbnail", "");
            if (thumb.isEmpty() && small != null) thumb = small.optString("thumbnail", "");
            if (!videoUrl.startsWith("https://") || !thumb.startsWith("https://")) continue;
            String user = hit.optString("user", "Pixabay contributor");
            String tags = hit.optString("tags", "Live Wallpaper");
            String pageUrl = hit.optString("pageURL", "https://pixabay.com/videos/");
            long duration = hit.optLong("duration", 0);
            String title = tags.length() > 54 ? tags.substring(0, 51) + "..." : tags;
            String attribution = "Pixabay · " + user + " · " + duration + " detik\n" + pageUrl;
            out.add(new Result(title, videoUrl, thumb, previewUrl, attribution,
                    "Pixabay · " + user, true, null, false));
        }
        return out;
    }

    private static String clean(String value) {
        if (value == null) return "";
        return value.replaceAll("<[^>]*>", "").replace("&nbsp;", " ")
                .replace("&amp;", "&").replace("&#039;", "'").trim();
    }

    private static String shortError(Exception e) {
        String message = e.getMessage();
        if (message == null || message.trim().isEmpty()) return e.getClass().getSimpleName();
        return message.length() > 100 ? message.substring(0, 100) : message;
    }

    private static void showGallery(Activity a, String title, List<Result> results, Runnable changed) {
        if (results == null || results.isEmpty()) {
            Toast.makeText(a, "Tidak ada hasil. Coba kata kunci lain.", Toast.LENGTH_LONG).show();
            return;
        }
        GridView grid = new GridView(a);
        grid.setNumColumns(GRID_COLUMNS);
        grid.setHorizontalSpacing(dp(a, 12));
        grid.setVerticalSpacing(dp(a, 12));
        grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);
        grid.setPadding(dp(a, 16), dp(a, 12), dp(a, 16), dp(a, 12));
        grid.setSelector(new ColorDrawable(Color.TRANSPARENT));
        grid.setFocusable(true);
        grid.setFocusableInTouchMode(true);
        grid.setAdapter(new GalleryAdapter(a, results));
        TextView hint = new TextView(a);
        hint.setText("Pilih thumbnail untuk melihat preview. Tekan OK pada remote untuk membuka.");
        hint.setTextColor(Color.LTGRAY);
        hint.setTextSize(13);
        hint.setPadding(dp(a, 18), dp(a, 8), dp(a, 18), dp(a, 8));
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        box.addView(hint, new LinearLayout.LayoutParams(-1, -2));
        box.addView(grid, new LinearLayout.LayoutParams(-1, dp(a, 500)));
        AlertDialog dialog = new AlertDialog.Builder(a).setTitle(title).setView(box)
                .setNegativeButton("Tutup", null).create();
        grid.setOnItemClickListener((parent, view, position, id) -> {
            Result r = results.get(position);
            dialog.dismiss();
            if (r.none) {
                prefs(a).edit().putString(Config.WALLPAPER_CHOICE_KEY, "none")
                        .putBoolean(ROTATION, false).apply();
                changed.run();
            } else previewResult(a, r, changed);
        });
        dialog.setOnShowListener(d -> {
            Window w = dialog.getWindow();
            if (w != null) {
                int width = a.getResources().getDisplayMetrics().widthPixels;
                int height = a.getResources().getDisplayMetrics().heightPixels;
                w.setLayout(Math.min(width - dp(a, 48), dp(a, 1180)),
                        Math.min(height - dp(a, 48), dp(a, 700)));
            }
            grid.requestFocus();
        });
        dialog.show();
    }

    private static final class GalleryAdapter extends BaseAdapter {
        private final Activity activity;
        private final List<Result> results;
        GalleryAdapter(Activity a, List<Result> items) { activity = a; results = items; }
        @Override public int getCount() { return results.size(); }
        @Override public Object getItem(int p) { return results.get(p); }
        @Override public long getItemId(int p) { return p; }
        @Override public View getView(int position, View recycled, ViewGroup parent) {
            Result r = results.get(position);
            LinearLayout card = new LinearLayout(activity);
            card.setOrientation(LinearLayout.VERTICAL);
            card.setPadding(dp(activity, 5), dp(activity, 5), dp(activity, 5), dp(activity, 7));
            card.setFocusable(true);
            card.setFocusableInTouchMode(false);
            card.setBackground(cardBackground(activity));
            ImageView image = new ImageView(activity);
            image.setScaleType(ImageView.ScaleType.CENTER_CROP);
            image.setBackgroundColor(Color.rgb(38, 43, 55));
            card.addView(image, new LinearLayout.LayoutParams(-1, dp(activity, 112)));
            loadThumbnail(activity, image, r);
            TextView name = new TextView(activity);
            name.setText((r.video ? "▶  " : "") + r.title);
            name.setTextColor(Color.WHITE);
            name.setTextSize(13);
            name.setMaxLines(2);
            name.setGravity(Gravity.CENTER_VERTICAL);
            name.setPadding(dp(activity, 5), dp(activity, 5), dp(activity, 5), 0);
            card.addView(name, new LinearLayout.LayoutParams(-1, dp(activity, 42)));
            TextView source = new TextView(activity);
            source.setText(r.source);
            source.setTextColor(Color.rgb(150, 220, 205));
            source.setTextSize(10);
            source.setMaxLines(1);
            source.setPadding(dp(activity, 5), 0, dp(activity, 5), 0);
            card.addView(source, new LinearLayout.LayoutParams(-1, dp(activity, 20)));
            card.setContentDescription(r.title + ", " + r.source);
            return card;
        }
    }

    private static StateListDrawable cardBackground(Context c) {
        GradientDrawable normal = new GradientDrawable();
        normal.setColor(Color.rgb(39, 44, 57));
        normal.setCornerRadius(dp(c, 8));
        normal.setStroke(dp(c, 1), Color.rgb(76, 88, 104));
        GradientDrawable focused = new GradientDrawable();
        focused.setColor(Color.rgb(48, 72, 83));
        focused.setCornerRadius(dp(c, 8));
        focused.setStroke(dp(c, 3), Color.rgb(91, 224, 194));
        StateListDrawable states = new StateListDrawable();
        states.addState(new int[]{android.R.attr.state_focused}, focused);
        states.addState(new int[]{android.R.attr.state_pressed}, focused);
        states.addState(new int[]{}, normal);
        return states;
    }

    private static void loadThumbnail(Context context, ImageView target, Result r) {
        String key = r.localFile != null ? r.localFile.getAbsolutePath() :
                (r.thumbnailUrl == null ? "" : r.thumbnailUrl);
        target.setTag(key);
        Bitmap cached = key.isEmpty() ? null : THUMB_MEMORY.get(key);
        if (cached != null) {
            target.setImageBitmap(cached);
            return;
        }
        if (key.isEmpty()) return;
        THUMB_WORKERS.execute(() -> {
            Bitmap bitmap = null;
            try {
                bitmap = r.localFile != null ? localThumbnail(r.localFile) : remoteThumbnail(r.thumbnailUrl);
                if (bitmap != null) THUMB_MEMORY.put(key, bitmap);
            } catch (Exception ignored) {}
            Bitmap ready = bitmap;
            target.post(() -> {
                if (ready != null && key.equals(target.getTag())) target.setImageBitmap(ready);
            });
        });
    }

    private static Bitmap localThumbnail(File file) throws Exception {
        if (file.getName().toLowerCase(Locale.ROOT).endsWith(".mp4")) {
            MediaMetadataRetriever retriever = new MediaMetadataRetriever();
            try {
                retriever.setDataSource(file.getAbsolutePath());
                return retriever.getFrameAtTime(500000, MediaMetadataRetriever.OPTION_CLOSEST_SYNC);
            } finally { retriever.release(); }
        }
        BitmapFactory.Options bounds = new BitmapFactory.Options();
        bounds.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(file.getAbsolutePath(), bounds);
        bounds.inSampleSize = sample(bounds.outWidth, bounds.outHeight, 480, 270);
        bounds.inJustDecodeBounds = false;
        return BitmapFactory.decodeFile(file.getAbsolutePath(), bounds);
    }

    private static Bitmap remoteThumbnail(String rawUrl) throws Exception {
        if (rawUrl == null || !rawUrl.startsWith("https://")) return null;
        HttpURLConnection c = (HttpURLConnection) new URL(rawUrl).openConnection();
        c.setConnectTimeout(10000);
        c.setReadTimeout(15000);
        c.setRequestProperty("User-Agent", "PBS-CleanYourTV/1.0.7 Android TV");
        try (InputStream in = c.getInputStream(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] b = new byte[8192]; int n;
            while ((n = in.read(b)) != -1) {
                if (out.size() + n > 5 * 1024 * 1024) throw new java.io.IOException("Thumbnail terlalu besar");
                out.write(b, 0, n);
            }
            byte[] bytes = out.toByteArray();
            BitmapFactory.Options bounds = new BitmapFactory.Options();
            bounds.inJustDecodeBounds = true;
            BitmapFactory.decodeByteArray(bytes, 0, bytes.length, bounds);
            if (bounds.outWidth <= 0 || bounds.outHeight <= 0) return null;
            BitmapFactory.Options options = new BitmapFactory.Options();
            options.inSampleSize = sample(bounds.outWidth, bounds.outHeight, 480, 270);
            return BitmapFactory.decodeByteArray(bytes, 0, bytes.length, options);
        } finally { c.disconnect(); }
    }

    private static int sample(int width, int height, int reqWidth, int reqHeight) {
        int n = 1;
        while (width / (n * 2) >= reqWidth && height / (n * 2) >= reqHeight) n *= 2;
        return Math.max(1, n);
    }

    private static void previewResult(Activity a, Result r, Runnable changed) {
        LinearLayout content = new LinearLayout(a);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(a, 12), dp(a, 8), dp(a, 12), dp(a, 8));
        View media;
        final VideoView video = r.video ? new VideoView(a) : null;
        if (r.video) {
            video.setFocusable(false);
            video.setFocusableInTouchMode(false);
            VideoView player = video;
            String videoPath = r.localFile != null ? r.localFile.getAbsolutePath() : r.previewUrl;
            if (videoPath != null && !videoPath.isEmpty()) {
                player.setOnPreparedListener(mp -> {
                    mp.setLooping(true);
                    mp.setVolume(0f, 0f);
                    player.start();
                });
                player.setOnErrorListener((mp, what, extra) -> {
                    Toast.makeText(a, "Preview video gagal pada perangkat ini. Video tetap dapat dicoba diunduh.", Toast.LENGTH_LONG).show();
                    return true;
                });
                if (r.localFile != null) player.setVideoPath(videoPath);
                else player.setVideoURI(Uri.parse(videoPath));
            }
            media = video;
        } else {
            ImageView image = new ImageView(a);
            image.setScaleType(ImageView.ScaleType.FIT_CENTER);
            image.setBackgroundColor(Color.rgb(20, 23, 30));
            loadThumbnail(a, image, r);
            media = image;
        }
        content.addView(media, new LinearLayout.LayoutParams(-1, dp(a, 390)));
        TextView attribution = new TextView(a);
        attribution.setText(r.attribution == null ? r.source : r.attribution);
        attribution.setTextColor(Color.LTGRAY);
        attribution.setTextSize(12);
        attribution.setPadding(dp(a, 4), dp(a, 8), dp(a, 4), dp(a, 4));
        content.addView(attribution, new LinearLayout.LayoutParams(-1, -2));
        AlertDialog dialog = new AlertDialog.Builder(a).setTitle(r.title).setView(content)
                .setPositiveButton(r.localFile == null ? "Unduh & Terapkan" : "Terapkan",
                        (d, w) -> {
                            if (r.none) {
                                prefs(a).edit().putString(Config.WALLPAPER_CHOICE_KEY, "none")
                                        .putBoolean(ROTATION, false).apply();
                                changed.run();
                            } else if (r.localFile != null) applyLocal(a, r.localFile, changed);
                            else download(a, r.url, r.title, r.attribution, changed);
                        })
                .setNegativeButton("Tutup", null).create();
        dialog.setOnDismissListener(d -> {
            if (r.video && video != null) {
                try { video.stopPlayback(); } catch (RuntimeException ignored) {}
            }
        });
        dialog.show();
        Window w = dialog.getWindow();
        if (w != null) {
            int width = a.getResources().getDisplayMetrics().widthPixels;
            w.setLayout(Math.min(width - dp(a, 60), dp(a, 980)), -2);
        }
    }

    private static void applyLocal(Activity a, File file, Runnable changed) {
        prefs(a).edit().putString(Config.WALLPAPER_CHOICE_KEY, file.getName())
                .putBoolean(ROTATION, false).apply();
        changed.run();
        Toast.makeText(a, "Wallpaper diterapkan: " + file.getName(), Toast.LENGTH_LONG).show();
    }

    private static void selectSaved(Activity a, Runnable changed) {
        List<File> files = new ArrayList<>();
        File theme = Config.dir(a);
        if (theme != null) {
            files.addAll(WallpaperRotation.images(new File(theme, "wallpapers")));
            File single = new File(theme, Config.WALLPAPER_NAME);
            if (single.isFile() && single.length() > 0) files.add(0, single);
        }
        File pbs = directory(a);
        files.addAll(WallpaperRotation.images(pbs));
        List<Result> results = new ArrayList<>();
        for (File file : files) results.add(Result.local(file));
        results.add(Result.noWallpaper());
        showGallery(a, "Wallpaper tersimpan di TV", results, changed);
    }

    private static void toggleRotation(Activity a, Runnable changed) {
        boolean enabled = prefs(a).getBoolean(ROTATION, false);
        List<File> files = WallpaperRotation.images(directory(a));
        if (!enabled && files.size() < 2) {
            Toast.makeText(a, "Rotasi memerlukan minimal dua wallpaper PBS.", Toast.LENGTH_LONG).show();
            return;
        }
        prefs(a).edit().putBoolean(ROTATION, !enabled)
                .putInt("pbs_wallpaper_rotation_minutes", 30)
                .remove(Config.WALLPAPER_CHOICE_KEY).apply();
        changed.run();
    }

    private static void urlDialog(Activity a, Runnable changed) {
        EditText input = new EditText(a);
        input.setSingleLine(true);
        input.setHint("https://.../wallpaper.jpg atau .mp4");
        input.setInputType(17);
        new AlertDialog.Builder(a).setTitle("Impor wallpaper HTTPS")
                .setMessage("Gambar: JPG, PNG, WebP (maks. 30 MB). Video: MP4 (maks. 80 MB), diputar tanpa suara.")
                .setView(input)
                .setPositiveButton("Unduh", (d, w) -> {
                    String url = input.getText().toString().trim();
                    if (!url.isEmpty()) download(a, url, "Wallpaper dari URL", "Sumber URL: " + url, changed);
                }).setNegativeButton("Batal", null).show();
    }

    private static void download(Activity a, String url, String title, String attribution, Runnable changed) {
        if (url == null || !url.startsWith("https://")) {
            Toast.makeText(a, "URL HTTPS tidak valid.", Toast.LENGTH_LONG).show();
            return;
        }
        Toast.makeText(a, "Mengunduh wallpaper...", Toast.LENGTH_SHORT).show();
        THUMB_WORKERS.execute(() -> {
            try {
                File file = downloadFile(a, url);
                if (attribution != null && !attribution.isEmpty()) {
                    File note = new File(file.getParentFile(), file.getName() + ".license.txt");
                    try (FileOutputStream out = new FileOutputStream(note)) {
                        out.write((title + "\n" + attribution + "\n").getBytes(StandardCharsets.UTF_8));
                    }
                }
                a.runOnUiThread(() -> {
                    if (a.isFinishing() || a.isDestroyed()) return;
                    prefs(a).edit().putString(Config.WALLPAPER_CHOICE_KEY, file.getName())
                            .putBoolean(ROTATION, false).apply();
                    Toast.makeText(a, "Wallpaper tersimpan: " + file.getName(), Toast.LENGTH_LONG).show();
                    changed.run();
                });
            } catch (Exception e) {
                a.runOnUiThread(() -> {
                    if (!a.isFinishing() && !a.isDestroyed())
                        Toast.makeText(a, "Unduh wallpaper gagal: " + shortError(e), Toast.LENGTH_LONG).show();
                });
            }
        });
    }

    private static File downloadFile(Context context, String rawUrl) throws Exception {
        URL url = new URL(rawUrl);
        if (!"https".equalsIgnoreCase(url.getProtocol()) || url.getUserInfo() != null)
            throw new IllegalArgumentException("Gunakan URL HTTPS publik.");
        HttpURLConnection connection = null;
        File temp = null;
        try {
            for (int redirects = 0; redirects <= 4; redirects++) {
                connection = (HttpURLConnection) url.openConnection();
                connection.setConnectTimeout(12000);
                connection.setReadTimeout(25000);
                connection.setInstanceFollowRedirects(false);
                connection.setRequestProperty("User-Agent", "PBS-CleanYourTV/1.0.7 Android TV");
                int code = connection.getResponseCode();
                if (code >= 300 && code < 400) {
                    String location = connection.getHeaderField("Location");
                    connection.disconnect();
                    if (location == null) throw new java.io.IOException("Redirect tidak valid.");
                    url = new URL(url, location);
                    if (!"https".equalsIgnoreCase(url.getProtocol()))
                        throw new java.io.IOException("Redirect non-HTTPS ditolak.");
                    continue;
                }
                if (code != 200) throw new java.io.IOException("HTTP " + code);
                String type = connection.getContentType() == null ? "" :
                        connection.getContentType().toLowerCase(Locale.ROOT);
                String path = url.getPath().toLowerCase(Locale.ROOT);
                String ext = path.endsWith(".jpeg") ? ".jpeg" : path.endsWith(".jpg") ? ".jpg"
                        : path.endsWith(".png") ? ".png" : path.endsWith(".webp") ? ".webp"
                        : path.endsWith(".mp4") ? ".mp4" : "";
                if (ext.isEmpty()) {
                    if (type.contains("image/jpeg")) ext = ".jpg";
                    else if (type.contains("image/png")) ext = ".png";
                    else if (type.contains("image/webp")) ext = ".webp";
                    else if (type.contains("video/mp4")) ext = ".mp4";
                }
                boolean video = ".mp4".equals(ext);
                boolean image = ".jpg".equals(ext) || ".jpeg".equals(ext) ||
                        ".png".equals(ext) || ".webp".equals(ext);
                if (!video && !image) throw new java.io.IOException("Format tidak didukung.");
                if (video && !type.isEmpty() && !type.contains("video/") && !type.contains("octet-stream"))
                    throw new java.io.IOException("Content-Type video tidak cocok.");
                if (image && !type.isEmpty() && !type.contains("image/") && !type.contains("octet-stream"))
                    throw new java.io.IOException("Content-Type gambar tidak cocok.");
                long limit = video ? MAX_VIDEO : MAX_IMAGE;
                long length = connection.getContentLengthLong();
                if (length > limit) throw new java.io.IOException("File melebihi batas ukuran.");
                File dir = directory(context);
                if (dir == null) throw new java.io.IOException("Penyimpanan internal tidak tersedia.");
                temp = new File(dir, ".pbs-download-" + System.currentTimeMillis() + ".part");
                long copied = 0;
                try (InputStream in = connection.getInputStream(); FileOutputStream out = new FileOutputStream(temp)) {
                    byte[] buffer = new byte[32768]; int n;
                    while ((n = in.read(buffer)) != -1) {
                        copied += n;
                        if (copied > limit) throw new java.io.IOException("File melebihi batas ukuran.");
                        out.write(buffer, 0, n);
                    }
                }
                if (copied < (video ? 100 * 1024 : 1024))
                    throw new java.io.IOException("File terlalu kecil atau kosong.");
                if (image) {
                    BitmapFactory.Options options = new BitmapFactory.Options();
                    options.inJustDecodeBounds = true;
                    BitmapFactory.decodeFile(temp.getAbsolutePath(), options);
                    if (options.outWidth <= 0 || options.outHeight <= 0)
                        throw new java.io.IOException("File bukan gambar yang valid.");
                }
                File target = new File(dir, "pbs_" + System.currentTimeMillis() + ext);
                if (!temp.renameTo(target)) {
                    try (InputStream in = new java.io.FileInputStream(temp);
                         FileOutputStream out = new FileOutputStream(target)) {
                        byte[] buffer = new byte[32768]; int n;
                        while ((n = in.read(buffer)) != -1) out.write(buffer, 0, n);
                    }
                    temp.delete();
                }
                temp = null;
                return target;
            }
            throw new java.io.IOException("Terlalu banyak redirect.");
        } finally {
            if (connection != null) connection.disconnect();
            if (temp != null) temp.delete();
        }
    }

    private static String cachedPixabayResponse(Context context, String url) throws Exception {
        byte[] digest = java.security.MessageDigest.getInstance("SHA-256")
                .digest(url.getBytes(StandardCharsets.UTF_8));
        StringBuilder hex = new StringBuilder();
        for (byte b : digest) hex.append(String.format(Locale.ROOT, "%02x", b & 0xff));
        File dir = new File(context.getCacheDir(), "pbs-pixabay-api");
        if (!dir.isDirectory() && !dir.mkdirs()) throw new java.io.IOException("Cache API tidak tersedia");
        File cache = new File(dir, hex + ".json");
        long now = System.currentTimeMillis();
        if (cache.isFile() && now - cache.lastModified() >= 0
                && now - cache.lastModified() < 24L * 60 * 60 * 1000) {
            try (InputStream in = new java.io.FileInputStream(cache);
                 ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] b = new byte[8192]; int n;
                while ((n = in.read(b)) != -1) {
                    if (out.size() + n > 5 * 1024 * 1024) throw new java.io.IOException("Cache API terlalu besar");
                    out.write(b, 0, n);
                }
                return out.toString("UTF-8");
            } catch (Exception ignored) {
                cache.delete();
            }
        }
        String body = getText(url, 5 * 1024 * 1024);
        File temp = new File(dir, hex + ".tmp");
        try (FileOutputStream out = new FileOutputStream(temp)) {
            out.write(body.getBytes(StandardCharsets.UTF_8));
            out.getFD().sync();
        }
        if (!temp.renameTo(cache)) {
            try (InputStream in = new java.io.FileInputStream(temp);
                 FileOutputStream out = new FileOutputStream(cache)) {
                byte[] b = new byte[8192]; int n;
                while ((n = in.read(b)) != -1) out.write(b, 0, n);
            }
            temp.delete();
        }
        return body;
    }

    private static String getText(String rawUrl, int maxBytes) throws Exception {
        URL url = new URL(rawUrl);
        if (!"https".equalsIgnoreCase(url.getProtocol())) throw new java.io.IOException("HTTPS required");
        HttpURLConnection c = (HttpURLConnection) url.openConnection();
        c.setConnectTimeout(12000);
        c.setReadTimeout(20000);
        c.setRequestProperty("User-Agent", "PBS-CleanYourTV/1.0.7 Android TV");
        try {
            int code = c.getResponseCode();
            InputStream stream = code >= 400 ? c.getErrorStream() : c.getInputStream();
            if (code != 200) {
                String detail = "";
                if (stream != null) try (InputStream in = stream; ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                    byte[] b = new byte[2048]; int n;
                    while ((n = in.read(b)) != -1 && out.size() < 4096) out.write(b, 0, n);
                    detail = out.toString("UTF-8");
                }
                throw new java.io.IOException("HTTP " + code + (detail.isEmpty() ? "" : ": " + detail));
            }
            try (InputStream in = stream; ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] b = new byte[8192]; int n;
                while ((n = in.read(b)) != -1) {
                    if (out.size() + n > maxBytes) throw new java.io.IOException("Response terlalu besar.");
                    out.write(b, 0, n);
                }
                return out.toString("UTF-8");
            }
        } finally { c.disconnect(); }
    }

    private static String licenseNote(File file) {
        try {
            File note = new File(file.getParentFile(), file.getName() + ".license.txt");
            if (note.isFile()) return new String(java.nio.file.Files.readAllBytes(note.toPath()), StandardCharsets.UTF_8);
        } catch (Exception ignored) {}
        return "File tersimpan di penyimpanan privat PBS.";
    }
}
'''

target = JAVA / "PbsWallpaperCenter.java"
target.write_text(gallery)

# Raise launcher version without changing the original package identity or signing key.
gradle = Path("launcher/app/build.gradle")
s = gradle.read_text()
s, n1 = re.subn(r'versionCode\s+19\b', 'versionCode 20', s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.6\.4'", "versionName '3.6.5'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher version bump anchors mismatch: code={n1}, name={n2}")
gradle.write_text(s)

# Fail fast if the new gallery or provider wiring is absent.
checks = {
    "four-column thumbnail grid": "setNumColumns(GRID_COLUMNS)" in gallery,
    "Wikimedia thumbnail source": "commonsSearch" in gallery and "thumburl" in gallery,
    "Pixabay video provider": "pixabayVideoSearch" in gallery and 'optJSONObject("medium")' in gallery and 'optJSONObject("small")' in gallery,
    "local API key setting": "pbs_wallpaper_pixabay_api_key" in gallery,
    "video preview": "setOnPreparedListener" in gallery and "setVolume(0f, 0f)" in gallery,
    "saved gallery": "Wallpaper tersimpan di TV" in gallery,
    "source attribution": "attribution" in gallery and "Pixabay" in gallery,
}
for name, ok in checks.items():
    print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()):
    raise SystemExit(1)

print("PBS CleanYourTV v1.0.7 Visual Wallpaper Gallery patch applied.")
