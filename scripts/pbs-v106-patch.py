from pathlib import Path
import re, sys

ROOT = Path("launcher/app/src/main")
JAVA = ROOT / "java/com/gathin/tvhome"

def once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    return text.replace(old, new, 1)

# ---------------------------------------------------------------------------
# 1) Smart Prayer: safe temporary media-volume boost and Friday reminder.
# ---------------------------------------------------------------------------
p = JAVA / "Adzan.java"
s = p.read_text()

if "PREF_AUTO_VOLUME" not in s:
    s = re.sub(
        r'(    static final String PREF_PRAYER = "[^"]+";[^\n]*\n)',
        r'\1    static final String PREF_AUTO_VOLUME = "pbs_adzan_auto_volume";\n'
        r'    static final String PREF_VOLUME_PERCENT = "pbs_adzan_volume_percent";\n'
        r'    static final String PREF_FRIDAY = "pbs_friday_reminder";\n',
        s, count=1
    )
    if "PREF_FRIDAY" not in s:
        raise RuntimeError("Adzan constants insertion failed")

if "savedMusicVolume" not in s:
    s = once(s, "    private static long lastScheduled;\n",
        "    private static long lastScheduled;\n"
        "    private static int savedMusicVolume = -1;\n"
        "    private static int forcedMusicVolume = -1;\n"
        "    private static boolean volumeAdjusted;\n",
        "Adzan volume state")

# Friday reminder is a separate PendingIntent so it never replaces the prayer alarm.
if "scheduleFridayReminder" not in s:
    off_old = """        if (mode(c) == OFF) {
            PendingIntent old = PendingIntent.getBroadcast(c, 0, intent,
                    PendingIntent.FLAG_NO_CREATE | PendingIntent.FLAG_IMMUTABLE);
            if (old != null) alarms.cancel(old);
            lastScheduled = 0;
            return;
        }"""
    off_new = """        if (mode(c) == OFF) {
            PendingIntent old = PendingIntent.getBroadcast(c, 0, intent,
                    PendingIntent.FLAG_NO_CREATE | PendingIntent.FLAG_IMMUTABLE);
            if (old != null) alarms.cancel(old);
            lastScheduled = 0;
            scheduleFridayReminder(c, alarms);
            return;
        }"""
    s = once(s, off_old, off_new, "Adzan OFF schedule")
    s = once(s, "        if (which < 0) return;\n        if (at == lastScheduled) return;\n",
        "        if (which < 0) { scheduleFridayReminder(c, alarms); return; }\n"
        "        if (at == lastScheduled) { scheduleFridayReminder(c, alarms); return; }\n",
        "Adzan next prayer schedule")
    s = once(s, "        lastScheduled = at;\n",
        "        lastScheduled = at;\n        scheduleFridayReminder(c, alarms);\n",
        "Adzan schedule completion")
    marker = "    /** The alarm went off: announce if it is still on time, then set the next one. */\n"
    helper = """    /** Independent Friday reminder at 11:00 local time; request code 5 cannot replace prayer alarms. */
    private static void scheduleFridayReminder(Context c, AlarmManager alarms) {
        Intent intent = new Intent(c, AdzanReceiver.class).setAction(AdzanReceiver.ACTION);
        if (!prefs(c).getBoolean(PREF_FRIDAY, true)) {
            PendingIntent old = PendingIntent.getBroadcast(c, 5, intent,
                    PendingIntent.FLAG_NO_CREATE | PendingIntent.FLAG_IMMUTABLE);
            if (old != null) alarms.cancel(old);
            return;
        }
        ZonedDateTime now = ZonedDateTime.now();
        java.time.LocalDate friday = now.toLocalDate().with(
                java.time.temporal.TemporalAdjusters.nextOrSame(java.time.DayOfWeek.FRIDAY));
        ZonedDateTime at = friday.atTime(11, 0).atZone(now.getZone());
        if (!at.isAfter(now)) at = at.plusWeeks(1);
        intent.putExtra(EXTRA_PRAYER, 5).putExtra(EXTRA_AT, at.toInstant().toEpochMilli());
        PendingIntent pi = PendingIntent.getBroadcast(c, 5, intent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        long millis = at.toInstant().toEpochMilli();
        if (android.os.Build.VERSION.SDK_INT < 31 || alarms.canScheduleExactAlarms())
            alarms.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, millis, pi);
        else
            alarms.setWindow(AlarmManager.RTC_WAKEUP, millis, 60_000, pi);
    }

"""
    s = once(s, marker, helper + marker, "Friday scheduler insertion")

    old_fired = """        int index = intent.getIntExtra(EXTRA_PRAYER, -1);
        long at = intent.getLongExtra(EXTRA_AT, 0);
        int mode = mode(c);"""
    new_fired = """        int index = intent.getIntExtra(EXTRA_PRAYER, -1);
        long at = intent.getLongExtra(EXTRA_AT, 0);
        if (index == 5) {
            if (!prefs(c).getBoolean(PREF_FRIDAY, true)) return;
            if (Math.abs(System.currentTimeMillis() - at) > 10 * 60_000L) return;
            android.os.PowerManager power = c.getSystemService(android.os.PowerManager.class);
            if (power != null && !power.isInteractive()) return;
            showBanner(c, 2, "Persiapan salat Jumat", false);
            return;
        }
        int mode = mode(c);"""
    s = once(s, old_fired, new_fired, "Friday alarm dispatch")

# Auto-volume is temporary. Restore only if the stream is still at the value PBS set;
# this avoids overwriting a manual volume change made during the adzan.
if "raiseAdzanVolume" not in s:
    methods = """    private static void raiseAdzanVolume(Context c) {
        if (!prefs(c).getBoolean(PREF_AUTO_VOLUME, true)) return;
        AudioManager audio = c.getSystemService(AudioManager.class);
        if (audio == null) return;
        int max = audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC);
        if (max <= 0) return;
        int percent = Math.max(30, Math.min(100, prefs(c).getInt(PREF_VOLUME_PERCENT, 80)));
        int target = Math.max(1, Math.min(max, Math.round(max * percent / 100f)));
        int before = audio.getStreamVolume(AudioManager.STREAM_MUSIC);
        if (before == target) return;
        try {
            audio.setStreamVolume(AudioManager.STREAM_MUSIC, target, 0);
            if (audio.getStreamVolume(AudioManager.STREAM_MUSIC) == target) {
                savedMusicVolume = before;
                forcedMusicVolume = target;
                volumeAdjusted = true;
            }
        } catch (RuntimeException ignored) {
            // Some TV firmware exposes a fixed or vendor-managed media stream.
        }
    }

    private static void restoreAdzanVolume(Context c) {
        if (!volumeAdjusted) return;
        try {
            AudioManager audio = c == null ? null : c.getSystemService(AudioManager.class);
            if (audio != null && savedMusicVolume >= 0
                    && audio.getStreamVolume(AudioManager.STREAM_MUSIC) == forcedMusicVolume) {
                audio.setStreamVolume(AudioManager.STREAM_MUSIC, savedMusicVolume, 0);
            }
        } catch (RuntimeException ignored) {
            // A fixed-volume TV may refuse the restore; do not interrupt the prayer reminder.
        } finally {
            savedMusicVolume = -1;
            forcedMusicVolume = -1;
            volumeAdjusted = false;
        }
    }

"""
    s = once(s, "    private static void chime(Context c) {\n", methods + "    private static void chime(Context c) {\n",
             "Adzan volume methods")
    play_anchor = "    private static boolean play(Context c, File f) {\n        stop();"
    s = once(s, play_anchor,
        "    private static boolean play(Context c, File f) {\n"
        "        stop();\n"
        "        audioContext = c.getApplicationContext();\n"
        "        raiseAdzanVolume(c);",
        "Adzan play volume hook")
    s = once(s, "        focus = null;\n        hideBanner();",
        "        focus = null;\n        restoreAdzanVolume(audioContext);\n        hideBanner();",
        "Adzan volume restore hook")

p.write_text(s)

# ---------------------------------------------------------------------------
# 2) Ramadan countdown: Imsak before dawn, buka puasa until Maghrib.
# ---------------------------------------------------------------------------
p = JAVA / "HomeWidgets.java"
s = p.read_text()
if "PREF_RAMADAN_MODE" not in s:
    s = once(s, '    static final String PREF_SHOW_PRAYER = "widget_prayer";\n',
        '    static final String PREF_SHOW_PRAYER = "widget_prayer";\n'
        '    static final String PREF_RAMADAN_MODE = "pbs_ramadan_mode";\n',
        "Ramadan preference")
ramadan_anchor = """        for (int p : PrayerTimes.PRAYERS) if (times[p] <= nowMin) current = p;
        if (prayerSkin != 0) {"""
ramadan_block = """        for (int p : PrayerTimes.PRAYERS) if (times[p] <= nowMin) current = p;
        boolean ramadan = prefs.getBoolean(PREF_RAMADAN_MODE, true)
                && hijriText(now, false).contains("Ramadhan");
        if (ramadan) {
            int imsakToday = Math.max(0, times[PrayerTimes.SUBUH] - 10);
            if (nowMin < imsakToday) {
                next = PrayerTimes.SUBUH;
                nextMinute = imsakToday;
                nextName = "Imsak";
            } else if (nowMin < times[PrayerTimes.MAGHRIB]) {
                next = PrayerTimes.MAGHRIB;
                nextMinute = times[PrayerTimes.MAGHRIB];
                nextName = "Buka puasa";
            } else {
                int[] tomorrow = PrayerTimes.adjusted(prefs, today.plusDays(1), lat, lon, elev, tz);
                next = PrayerTimes.SUBUH;
                nextMinute = Math.max(0, tomorrow[PrayerTimes.SUBUH] - 10) + 1440;
                nextName = "Imsak";
            }
        }
        if (prayerSkin != 0) {"""
s = once(s, ramadan_anchor, ramadan_block, "Ramadan countdown")
s = once(s, "        if (current >= 0 && nowMin - times[current] < 15) {",
            "        if (!ramadan && current >= 0 && nowMin - times[current] < 15) {",
            "Ramadan countdown display override")
p.write_text(s)

# ---------------------------------------------------------------------------
# 3) Wallpaper Center: online Commons search, HTTPS import, local collection,
#    safe MP4 playback, and opt-in PBS wallpaper rotation.
# ---------------------------------------------------------------------------
p = JAVA / "WallpaperRotation.java"
s = p.read_text()
old = """            if (entry.isFile() && entry.length() > 0 && entry.length() <= 10 * 1024 * 1024
                    && (name.endsWith(".jpg") || name.endsWith(".jpeg")
                    || name.endsWith(".png") || name.endsWith(".webp"))) {"""
new = """            boolean video = name.endsWith(".mp4");
            boolean image = name.endsWith(".jpg") || name.endsWith(".jpeg")
                    || name.endsWith(".png") || name.endsWith(".webp");
            long maxBytes = video ? 80L * 1024 * 1024 : 10L * 1024 * 1024;
            if (entry.isFile() && entry.length() > 0 && entry.length() <= maxBytes && (image || video)) {"""
s = once(s, old, new, "Wallpaper MP4 collection support")
p.write_text(s)

p = JAVA / "Config.java"
s = p.read_text()
old = """        List<File> wallpapers = new ArrayList<>();
        if (rotationMinutes > 0 && dir != null && wallpaperEnabled) {
            wallpapers.addAll(WallpaperRotation.images(new File(dir, "wallpapers")));
        }
        if (wallpapers.isEmpty() && wallpaper != null) wallpapers.add(wallpaper);
        // An on-TV wallpaper pick overrides the theme: a filename from the wallpapers/
        // collection, or "none". Unset means the theme decides (off by default).
        String wallpaperChoice = choices.getString(WALLPAPER_CHOICE_KEY, null);
        List<File> chosen = WallpaperRotation.chosen(dir == null ? Collections.emptyList()
                : WallpaperRotation.images(new File(dir, "wallpapers")), wallpaper, wallpaperChoice);"""
new = """        List<File> wallpapers = new ArrayList<>();
        if (rotationMinutes > 0 && dir != null && wallpaperEnabled) {
            wallpapers.addAll(WallpaperRotation.images(new File(dir, "wallpapers")));
        }
        if (wallpapers.isEmpty() && wallpaper != null) wallpapers.add(wallpaper);

        // PBS downloads live in app-private storage; they are not mixed into a theme unless selected
        // or the owner explicitly enables PBS rotation.
        File pbsWallpaperDir = new File(ctx.getFilesDir(), "pbs-wallpapers");
        List<File> pbsWallpapers = WallpaperRotation.images(pbsWallpaperDir);
        if (choices.getBoolean("pbs_wallpaper_rotation", false) && pbsWallpapers.size() > 1) {
            wallpapers.clear();
            wallpapers.addAll(pbsWallpapers);
            rotationMinutes = Math.max(1, Math.min(1440,
                    choices.getInt("pbs_wallpaper_rotation_minutes", 30)));
            wallpaper = null;
            wallpaperEnabled = true;
        }
        // An on-TV wallpaper pick can select a theme or PBS file by filename, or "none".
        String wallpaperChoice = choices.getString(WALLPAPER_CHOICE_KEY, null);
        List<File> selectableWallpapers = new ArrayList<>();
        if (dir != null) selectableWallpapers.addAll(WallpaperRotation.images(new File(dir, "wallpapers")));
        selectableWallpapers.addAll(pbsWallpapers);
        List<File> chosen = WallpaperRotation.chosen(selectableWallpapers, wallpaper, wallpaperChoice);"""
s = once(s, old, new, "Config PBS wallpaper source")
p.write_text(s)

# WallpaperPlayer: VideoView is kept below launcher cards, muted, looped and lifecycle-bound.
p = JAVA / "WallpaperPlayer.java"
s = p.read_text()
if "import android.widget.VideoView;" not in s:
    s = once(s, "import android.widget.TextView;\n", "import android.widget.TextView;\nimport android.widget.VideoView;\n",
             "WallpaperPlayer VideoView import")
if "private final VideoView video;" not in s:
    s = once(s, "    private final ImageView image;\n",
        "    private final ImageView image;\n"
        "    private final VideoView video;\n"
        "    private File videoFile;\n"
        "    private boolean videoPrepared;\n",
        "WallpaperPlayer video fields")
old_ctor = """        image = new ImageView(context);
        image.setScaleType(ImageView.ScaleType.CENTER_CROP);
        image.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        names = config.wallpaperCaptions && config.wallpaperEnabled && !files.isEmpty()
                ? WallpaperCaptions.read(files.get(0).getParentFile()) : Collections.emptyMap();
        caption = names.isEmpty() ? null : makeCaption(context, root);
        if (config.wallpaperEnabled && !files.isEmpty()) {
            root.addView(image, 0, new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            showFirst();
        }"""
new_ctor = """        image = new ImageView(context);
        image.setScaleType(ImageView.ScaleType.CENTER_CROP);
        image.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        video = new VideoView(context);
        video.setVisibility(View.GONE);
        video.setFocusable(false);
        video.setFocusableInTouchMode(false);
        video.setOnPreparedListener(mp -> {
            mp.setLooping(true);
            mp.setVolume(0f, 0f);
            videoPrepared = true;
            if (active && !closed && video.getVisibility() == View.VISIBLE) video.start();
        });
        video.setOnErrorListener((mp, what, extra) -> {
            videoPrepared = false;
            videoFile = null;
            video.setVisibility(View.GONE);
            root.setBackgroundColor(backgroundColor);
            Log.w("TvHome.Wallpaper", "Video wallpaper playback failed: " + what + "/" + extra);
            return true;
        });
        names = config.wallpaperCaptions && config.wallpaperEnabled && !files.isEmpty()
                ? WallpaperCaptions.read(files.get(0).getParentFile()) : Collections.emptyMap();
        caption = names.isEmpty() ? null : makeCaption(context, root);
        if (config.wallpaperEnabled && !files.isEmpty()) {
            FrameLayout.LayoutParams full = new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
            root.addView(video, 0, full);
            root.addView(image, 0, new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            showFirst();
        }"""
s = once(s, old_ctor, new_ctor, "WallpaperPlayer constructor")

s = once(s, """    void start() {
        active = true;
        update();
    }

    void stop() {
        active = false;
    }""",
"""    void start() {
        active = true;
        if (videoPrepared && video.getVisibility() == View.VISIBLE && !video.isPlaying()) video.start();
        update();
    }

    void stop() {
        active = false;
        if (videoPrepared && video.isPlaying()) video.pause();
    }""", "WallpaperPlayer lifecycle start/stop")

s = once(s, """        image.setImageDrawable(null);
        // The renderer may still have a queued frame""",
"""        image.setImageDrawable(null);
        if (video.isPlaying()) video.stopPlayback();
        videoPrepared = false;
        videoFile = null;
        video.setVisibility(View.GONE);
        // The renderer may still have a queued frame""", "WallpaperPlayer memory pressure")

s = once(s, """        while (first != null) {
            Bitmap bitmap = decode(first);""",
"""        while (first != null) {
            if (isVideo(first)) {
                showVideo(first);
                displayed = first.getName();
                showCaption(false);
                if (!displayed.equals(previous)) {
                    preferences.edit().putString("image", displayed)
                            .putLong("changed", System.currentTimeMillis()).apply();
                }
                return;
            }
            Bitmap bitmap = decode(first);""", "WallpaperPlayer initial video")

s = once(s, """        File next = selected;
        loading = true;""",
"""        File next = selected;
        if (isVideo(next)) {
            showVideo(next);
            displayed = next.getName();
            showCaption(true);
            if (!displayed.equals(previous) || changed == 0) {
                preferences.edit().putString("image", displayed)
                        .putLong("changed", System.currentTimeMillis()).apply();
            }
            return;
        }
        loading = true;""", "WallpaperPlayer video rotation")

s = once(s, """    private void show(Bitmap bitmap) {
        Bitmap old = current;
        current = bitmap;""",
"""    private void show(Bitmap bitmap) {
        if (videoFile != null || videoPrepared) {
            try { video.stopPlayback(); } catch (RuntimeException ignored) {}
            videoPrepared = false;
            videoFile = null;
            video.setVisibility(View.GONE);
        }
        image.setVisibility(View.VISIBLE);
        Bitmap old = current;
        current = bitmap;""", "WallpaperPlayer image switch")

video_methods = """    private static boolean isVideo(File file) {
        return file != null && file.getName().toLowerCase(java.util.Locale.ROOT).endsWith(".mp4");
    }

    /** Muted, looping MP4 background. VideoView is paused whenever Home loses foreground. */
    private void showVideo(File file) {
        if (file == null || !file.isFile()) return;
        if (current != null) {
            Bitmap old = current;
            current = null;
            image.setImageDrawable(null);
            image.postDelayed(old::recycle, 500);
        }
        image.setVisibility(View.GONE);
        video.setVisibility(View.VISIBLE);
        root.setBackground(null);
        if (file.equals(videoFile) && videoPrepared) {
            if (active && !video.isPlaying()) video.start();
            return;
        }
        try { video.stopPlayback(); } catch (RuntimeException ignored) {}
        videoPrepared = false;
        videoFile = file;
        video.setVideoPath(file.getAbsolutePath());
    }

"""
s = once(s, "    private Bitmap decode(File file) {\n", video_methods + "    private Bitmap decode(File file) {\n",
         "WallpaperPlayer video methods")
s = once(s, "    private Bitmap decode(File file) {\n        try {",
            "    private Bitmap decode(File file) {\n        if (isVideo(file)) return null;\n        try {",
            "WallpaperPlayer decode video guard")
s = once(s, """    void close() {
        active = false;
        closed = true;
        decoder.shutdownNow();
    }""",
"""    void close() {
        active = false;
        closed = true;
        try { video.stopPlayback(); } catch (RuntimeException ignored) {}
        videoPrepared = false;
        videoFile = null;
        decoder.shutdownNow();
    }""", "WallpaperPlayer close")
p.write_text(s)

# ---------------------------------------------------------------------------
# 4) PBS Wallpaper Center UI and network import/search helper.
# ---------------------------------------------------------------------------
center = r'''package com.gathin.tvhome;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.BitmapFactory;
import android.widget.EditText;
import android.widget.Toast;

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

final class PbsWallpaperCenter {
    private static final String ROTATION = "pbs_wallpaper_rotation";
    private static final long MAX_IMAGE = 30L * 1024 * 1024;
    private static final long MAX_VIDEO = 80L * 1024 * 1024;

    private static final class Result {
        final String title, url, attribution;
        Result(String title, String url, String attribution) {
            this.title = title; this.url = url; this.attribution = attribution;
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

    static void show(Activity a, Runnable changed) {
        boolean rotation = prefs(a).getBoolean(ROTATION, false);
        String[] actions = {
                "Cari wallpaper online (Wikimedia Commons)",
                "Impor URL HTTPS (gambar / MP4)",
                "Pilih wallpaper tersimpan",
                "Rotasi otomatis PBS: " + (rotation ? "Aktif" : "Mati"),
                "Matikan wallpaper",
                "Ikuti wallpaper tema"
        };
        new AlertDialog.Builder(a).setTitle("PBS Wallpaper Center")
                .setItems(actions, (d, which) -> {
                    if (which == 0) searchDialog(a, changed);
                    else if (which == 1) urlDialog(a, changed);
                    else if (which == 2) selectSaved(a, changed);
                    else if (which == 3) toggleRotation(a, changed);
                    else if (which == 4) {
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
        String[] labels = new String[files.size() + 1];
        for (int i = 0; i < files.size(); i++) {
            String name = files.get(i).getName();
            labels[i] = name.toLowerCase(Locale.ROOT).endsWith(".mp4") ? "▶  " + name : name;
        }
        labels[files.size()] = "Tanpa wallpaper";
        String current = prefs(a).getString(Config.WALLPAPER_CHOICE_KEY, null);
        int checked = "none".equals(current) ? files.size() : indexOf(files, current);
        new AlertDialog.Builder(a).setTitle("Pilih wallpaper")
                .setSingleChoiceItems(labels, checked, (dialog, which) -> {
                    dialog.dismiss();
                    SharedPreferences.Editor edit = prefs(a).edit().putBoolean(ROTATION, false);
                    if (which == files.size()) edit.putString(Config.WALLPAPER_CHOICE_KEY, "none");
                    else edit.putString(Config.WALLPAPER_CHOICE_KEY, files.get(which).getName());
                    edit.apply();
                    changed.run();
                })
                .setNeutralButton("Ikuti tema", (dialog, which) -> {
                    prefs(a).edit().remove(Config.WALLPAPER_CHOICE_KEY)
                            .putBoolean(ROTATION, false).apply();
                    changed.run();
                }).setNegativeButton("Batal", null).show();
    }

    private static int indexOf(List<File> files, String name) {
        if (name == null) return -1;
        for (int i = 0; i < files.size(); i++)
            if (files.get(i).getName().equals(name)) return i;
        return -1;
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

    private static void searchDialog(Activity a, Runnable changed) {
        EditText query = new EditText(a);
        query.setSingleLine(true);
        query.setHint("Contoh: ocean, nature, mosque, space");
        new AlertDialog.Builder(a).setTitle("Cari wallpaper online")
                .setMessage("Sumber: Wikimedia Commons. Lisensi dan atribusi disimpan bersama file.")
                .setView(query)
                .setPositiveButton("Cari", (d, w) -> {
                    String q = query.getText().toString().trim();
                    if (!q.isEmpty()) search(a, q, changed);
                }).setNegativeButton("Batal", null).show();
    }

    private static void search(Activity a, String query, Runnable changed) {
        Toast.makeText(a, "Mencari wallpaper...", Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            try {
                List<Result> results = commonsSearch(query);
                a.runOnUiThread(() -> {
                    if (a.isFinishing() || a.isDestroyed()) return;
                    if (results.isEmpty()) {
                        Toast.makeText(a, "Tidak ada hasil wallpaper.", Toast.LENGTH_LONG).show();
                        return;
                    }
                    String[] labels = new String[results.size()];
                    for (int i = 0; i < results.size(); i++) labels[i] = results.get(i).title;
                    new AlertDialog.Builder(a).setTitle("Hasil Wikimedia Commons")
                            .setItems(labels, (dialog, which) -> {
                                Result r = results.get(which);
                                download(a, r.url, r.title, r.attribution, changed);
                            }).setNegativeButton("Tutup", null).show();
                });
            } catch (Exception e) {
                a.runOnUiThread(() -> {
                    if (!a.isFinishing() && !a.isDestroyed())
                        Toast.makeText(a, "Pencarian gagal: " + e.getClass().getSimpleName(), Toast.LENGTH_LONG).show();
                });
            }
        }, "pbs-wallpaper-search").start();
    }

    private static List<Result> commonsSearch(String query) throws Exception {
        String q = URLEncoder.encode(query + " filetype:bitmap", "UTF-8");
        String endpoint = "https://commons.wikimedia.org/w/api.php?action=query&generator=search"
                + "&gsrsearch=" + q + "&gsrnamespace=6&gsrlimit=12&prop=imageinfo"
                + "&iiprop=url%7Cextmetadata&iiurlwidth=1920&format=json";
        JSONObject root = new JSONObject(getText(endpoint, 3 * 1024 * 1024));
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
            String url = image.optString("thumburl", image.optString("url", ""));
            if (!url.startsWith("https://")) continue;
            JSONObject meta = image.optJSONObject("extmetadata");
            String license = meta == null ? "Lisensi lihat halaman sumber"
                    : clean(meta.optJSONObject("LicenseShortName") == null ? ""
                    : meta.optJSONObject("LicenseShortName").optString("value", ""));
            String artist = meta == null ? "" : clean(meta.optJSONObject("Artist") == null ? ""
                    : meta.optJSONObject("Artist").optString("value", ""));
            String title = clean(page.optString("title", "Wallpaper"));
            String attribution = "Sumber: https://commons.wikimedia.org/wiki/" + title.replace(' ', '_')
                    + "\nLisensi: " + license + "\nKreator: " + artist;
            out.add(new Result(title + (license.isEmpty() ? "" : " · " + license), url, attribution));
        }
        return out;
    }

    private static String clean(String value) {
        if (value == null) return "";
        return value.replaceAll("<[^>]*>", "").replace("&nbsp;", " ").trim();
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
        Toast.makeText(a, "Mengunduh wallpaper...", Toast.LENGTH_SHORT).show();
        new Thread(() -> {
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
                        Toast.makeText(a, "Unduh wallpaper gagal: " + e.getMessage(), Toast.LENGTH_LONG).show();
                });
            }
        }, "pbs-wallpaper-download").start();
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
                connection.setRequestProperty("User-Agent", "PBS-CleanYourTV/1.0.6 (Android TV)");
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
                String type = connection.getContentType() == null ? "" : connection.getContentType().toLowerCase(Locale.ROOT);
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
                boolean image = ".jpg".equals(ext) || ".jpeg".equals(ext) || ".png".equals(ext) || ".webp".equals(ext);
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
                    byte[] buffer = new byte[32768];
                    int n;
                    while ((n = in.read(buffer)) != -1) {
                        copied += n;
                        if (copied > limit) throw new java.io.IOException("File melebihi batas ukuran.");
                        out.write(buffer, 0, n);
                    }
                }
                if (copied < (video ? 100 * 1024 : 1024)) throw new java.io.IOException("File terlalu kecil atau kosong.");
                if (image) {
                    BitmapFactory.Options options = new BitmapFactory.Options();
                    options.inJustDecodeBounds = true;
                    BitmapFactory.decodeFile(temp.getAbsolutePath(), options);
                    if (options.outWidth <= 0 || options.outHeight <= 0)
                        throw new java.io.IOException("File bukan gambar yang valid.");
                }
                File target = new File(dir, "pbs_" + System.currentTimeMillis() + ext);
                if (!temp.renameTo(target)) {
                    try (InputStream in = new java.io.FileInputStream(temp); FileOutputStream out = new FileOutputStream(target)) {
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

    private static String getText(String rawUrl, int maxBytes) throws Exception {
        URL url = new URL(rawUrl);
        if (!"https".equalsIgnoreCase(url.getProtocol())) throw new java.io.IOException("HTTPS required");
        HttpURLConnection c = (HttpURLConnection) url.openConnection();
        c.setConnectTimeout(12000);
        c.setReadTimeout(20000);
        c.setRequestProperty("User-Agent", "PBS-CleanYourTV/1.0.6 (Android TV)");
        try (InputStream in = c.getInputStream(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] b = new byte[8192]; int n;
            while ((n = in.read(b)) != -1) {
                if (out.size() + n > maxBytes) throw new java.io.IOException("Response terlalu besar.");
                out.write(b, 0, n);
            }
            return out.toString("UTF-8");
        } finally {
            c.disconnect();
        }
    }
}
'''
(JAVA / "PbsWallpaperCenter.java").write_text(center)

# Wire Wallpaper Center into the existing settings row.
p = JAVA / "LauncherSettingsActivity.java"
s = p.read_text()
s = once(s, "    private TextView adzanChoice;\n",
    "    private TextView adzanChoice;\n"
    "    private TextView adzanVolumeChoice;\n"
    "    private TextView adzanFridayChoice;\n",
    "Settings adzan fields")

s = once(s, "    private void showWallpaperPicker() {\n",
"""    private void showWallpaperPicker() {
        PbsWallpaperCenter.show(this, () -> {
            changed();
            refresh();
        });
    }

    private void showWallpaperPickerLegacyRemoved() {
""", "Wallpaper Center entry point")
# Remove the old picker body but keep a syntactically valid unused empty method.
start = s.find("    private void showWallpaperPickerLegacyRemoved() {")
if start >= 0:
    end = s.find("\n    /** Off, then every app", start)
    if end < 0: raise RuntimeError("legacy wallpaper picker end not found")
    s = s[:start] + s[end:]

# Insert Ramadan toggle in widget settings.
if "ramadanModeChoice" not in s:
    anchor = "        skinLabels.run();"
    add = """        skinLabels.run();
        TextView ramadanModeChoice = findViewById(R.id.ramadanModeChoice);
        Runnable ramadanLabel = () -> ramadanModeChoice.setText("Mode Ramadan otomatis: "
                + (choices.getBoolean(HomeWidgets.PREF_RAMADAN_MODE, true) ? "Aktif" : "Mati"));
        ramadanLabel.run();
        ramadanModeChoice.setOnClickListener(v -> {
            choices.edit().putBoolean(HomeWidgets.PREF_RAMADAN_MODE,
                    !choices.getBoolean(HomeWidgets.PREF_RAMADAN_MODE, true)).apply();
            changed();
            ramadanLabel.run();
        });
"""
    method_start = s.find("private void setUpWidgets()")
    if method_start < 0: raise RuntimeError("setUpWidgets method not found")
    insert_at = s.find(anchor, method_start)
    if insert_at < 0: raise RuntimeError("skinLabels run not found in setUpWidgets")
    s = s[:insert_at] + add + s[insert_at + len(anchor):]

# Adzan volume and Friday rows.
if "adzanVolumeChoice = findViewById" not in s:
    anchor = """        adzanSubuhFile.setOnClickListener(v -> PbsAdzanOnline.show(this, true, () -> {
            fileLabels.run();
            refreshAdzan();
        }));
"""
    add = anchor + """        adzanVolumeChoice = findViewById(R.id.adzanVolumeChoice);
        adzanVolumeChoice.setOnClickListener(v -> {
            boolean auto = choices.getBoolean(Adzan.PREF_AUTO_VOLUME, true);
            int percent = choices.getInt(Adzan.PREF_VOLUME_PERCENT, 80);
            int selected = !auto ? 4 : percent <= 70 ? 0 : percent <= 80 ? 1 : percent <= 90 ? 2 : 3;
            String[] options = {"Otomatis 70%", "Otomatis 80%", "Otomatis 90%", "Otomatis 100%", "Tidak mengubah volume"};
            new AlertDialog.Builder(this).setTitle("Volume saat adzan")
                    .setSingleChoiceItems(options, selected, (dialog, which) -> {
                        if (which == 4) choices.edit().putBoolean(Adzan.PREF_AUTO_VOLUME, false).apply();
                        else choices.edit().putBoolean(Adzan.PREF_AUTO_VOLUME, true)
                                .putInt(Adzan.PREF_VOLUME_PERCENT, new int[]{70,80,90,100}[which]).apply();
                        dialog.dismiss();
                        refreshAdzan();
                    }).setNegativeButton("Batal", null).show();
        });
        adzanFridayChoice = findViewById(R.id.adzanFridayChoice);
        adzanFridayChoice.setOnClickListener(v -> {
            choices.edit().putBoolean(Adzan.PREF_FRIDAY,
                    !choices.getBoolean(Adzan.PREF_FRIDAY, true)).apply();
            Adzan.schedule(this);
            refreshAdzan();
        });
"""
    s = once(s, anchor, add, "Settings adzan volume and Friday")
anchor = "        int mode = Adzan.mode(this);\n"
add = """        int mode = Adzan.mode(this);
        if (adzanVolumeChoice != null) {
            boolean autoVolume = choices.getBoolean(Adzan.PREF_AUTO_VOLUME, true);
            int percent = choices.getInt(Adzan.PREF_VOLUME_PERCENT, 80);
            adzanVolumeChoice.setText("Volume adzan: " + (autoVolume ? "Otomatis " + percent + "%" : "Tidak diubah"));
        }
        if (adzanFridayChoice != null) {
            adzanFridayChoice.setText("Pengingat salat Jumat: "
                    + (choices.getBoolean(Adzan.PREF_FRIDAY, true) ? "Aktif · Jumat 11.00" : "Mati"));
        }
"""
s = once(s, anchor, add, "Settings adzan labels")
p.write_text(s)

# Add new settings rows without changing the existing layout hierarchy.
p = ROOT / "res/layout/activity_launcher_settings.xml"
s = p.read_text()
if 'android:id="@+id/ramadanModeChoice"' not in s:
    anchor = """        <TextView
            android:id="@+id/prayerOffsetsChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />
"""
    s = once(s, anchor, anchor + """        <TextView
            android:id="@+id/ramadanModeChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />
""", "XML Ramadan row")
if 'android:id="@+id/adzanVolumeChoice"' not in s:
    anchor = """        <TextView
            android:id="@+id/adzanSubuhFileChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />
"""
    s = once(s, anchor, anchor + """        <TextView
            android:id="@+id/adzanVolumeChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />
        <TextView
            android:id="@+id/adzanFridayChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />
""", "XML adzan rows")
p.write_text(s)

# Manifest: media volume control is a normal permission; no storage permission is needed.
p = ROOT / "AndroidManifest.xml"
s = p.read_text()
if "android.permission.MODIFY_AUDIO_SETTINGS" not in s:
    s = once(s, '    <uses-permission android:name="android.permission.INTERNET" />\n',
        '    <uses-permission android:name="android.permission.INTERNET" />\n'
        '    <uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS" />\n',
        "Manifest audio permission")
p.write_text(s)

# Static assertions to fail fast before Gradle if a feature hook is missing.
checks = {
    "Adzan volume": "raiseAdzanVolume" in (JAVA / "Adzan.java").read_text(),
    "Friday reminder": "scheduleFridayReminder" in (JAVA / "Adzan.java").read_text(),
    "Ramadan countdown": "Buka puasa" in (JAVA / "HomeWidgets.java").read_text(),
    "Wallpaper Center": (JAVA / "PbsWallpaperCenter.java").is_file(),
    "MP4 renderer": "private void showVideo(File file)" in (JAVA / "WallpaperPlayer.java").read_text(),
    "PBS media selection": "pbsWallpaperDir" in (JAVA / "Config.java").read_text(),
}
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + " " + name)
if not all(checks.values()):
    sys.exit(1)