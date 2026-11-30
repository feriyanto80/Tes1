from pathlib import Path
import re

ROOT = Path(".")
JAVA = ROOT / "launcher/app/src/main/java/com/gathin/tvhome"

def once(path, old, new, label):
    text = path.read_text()
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(text.replace(old, new, 1))

# The Manager writes to Android's app-specific external files directory over the already-paired
# ADB sync channel. The launcher consumes the marker itself; no exported receiver or shell command.
p = JAVA / "PbsWallpaperCenter.java"
s = p.read_text()
if "import java.io.FileInputStream;" not in s:
    s = s.replace("import java.io.File;\n", "import java.io.File;\nimport java.io.FileInputStream;\n", 1)
p.write_text(s)

old = '''    private static File directory(Context c) {
        File d = new File(c.getFilesDir(), "pbs-wallpapers");
        if (!d.isDirectory() && !d.mkdirs()) return null;
        return d;
    }'''
new = '''    private static File directory(Context c) {
        File root = Config.dir(c);
        if (root == null) root = c.getFilesDir();
        File d = new File(root, "pbs-wallpapers");
        if (!d.isDirectory() && !d.mkdirs()) return null;

        // Migrate v1.0.6/v1.0.7 local downloads from internal filesDir without deleting the originals.
        File legacy = new File(c.getFilesDir(), "pbs-wallpapers");
        if (legacy.isDirectory() && !legacy.equals(d)) {
            File[] entries = legacy.listFiles();
            if (entries != null) for (File source : entries) {
                if (!source.isFile() || source.length() <= 0) continue;
                File target = new File(d, source.getName());
                if (target.exists()) continue;
                try (FileInputStream in = new FileInputStream(source);
                     FileOutputStream out = new FileOutputStream(target)) {
                    byte[] buffer = new byte[32768];
                    int n;
                    while ((n = in.read(buffer)) > 0) out.write(buffer, 0, n);
                } catch (Exception ignored) {}
            }
        }
        return d;
    }'''
once(p, old, new, "PBS wallpaper directory migration")
s = p.read_text()
old = '''    private static String pixabayKey(Context c) {
        return prefs(c).getString(PIXABAY_KEY, "").trim();
    }'''
new = '''    private static String pixabayKey(Context c) {
        // The phone Manager is the preferred key authority. The file is in this package's private
        // app-specific external directory and is written only through the paired ADB session.
        File dir = directory(c);
        File managed = dir == null ? null : new File(dir, "pbs-manager-pixabay-key.txt");
        if (managed != null && managed.isFile() && managed.length() <= 4096) {
            try (FileInputStream in = new FileInputStream(managed);
                 ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[512];
                int n;
                while ((n = in.read(buffer)) > 0) out.write(buffer, 0, n);
                return new String(out.toByteArray(), StandardCharsets.UTF_8).trim();
            } catch (Exception ignored) {}
        }
        return prefs(c).getString(PIXABAY_KEY, "").trim();
    }'''
once(p, old, new, "Manager-synced Pixabay key")

# Config consumes a one-shot filename marker after the asset has been completely pushed and verified.
# The file choice is validated before it reaches SharedPreferences; arbitrary paths are never accepted.
p = JAVA / "Config.java"
s = p.read_text()
for imp in ("import java.io.ByteArrayOutputStream;\n", "import java.io.FileInputStream;\n", "import java.nio.charset.StandardCharsets;\n", "import java.util.Locale;\n"):
    if imp.strip() not in s:
        anchor = "import java.io.File;\n" if imp.startswith("import java.io.") else "import java.util.List;\n"
        if anchor not in s:
            raise RuntimeError("Config import anchor missing for " + imp.strip())
        s = s.replace(anchor, anchor + imp, 1)

marker = "    static Config load(Context ctx) {"
consume = '''    static boolean consumePbsManagerDrop(Context ctx) {
        File root = dir(ctx);
        if (root == null) root = ctx.getFilesDir();
        File folder = new File(root, "pbs-wallpapers");
        if (!folder.isDirectory() && !folder.mkdirs()) return false;
        File marker = new File(folder, "pbs-manager-current.txt");
        if (!marker.isFile() || marker.length() <= 0 || marker.length() > 128) return false;

        String name;
        try (FileInputStream in = new FileInputStream(marker);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[128];
            int n;
            while ((n = in.read(buffer)) > 0) {
                if (out.size() + n > 128) return false;
                out.write(buffer, 0, n);
            }
            name = new String(out.toByteArray(), StandardCharsets.UTF_8).trim();
        } catch (Exception failure) {
            return false;
        }

        if (!name.matches("^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")) return false;
        String lower = name.toLowerCase(Locale.ROOT);
        if (!(lower.endsWith(".jpg") || lower.endsWith(".jpeg") || lower.endsWith(".png")
                || lower.endsWith(".webp") || lower.endsWith(".mp4"))) return false;
        File selected = new File(folder, name);
        if (!selected.isFile() || selected.length() <= 0 || selected.length() > 80L * 1024 * 1024) return false;

        SharedPreferences prefs = ctx.getSharedPreferences(SETTINGS_NAME, Context.MODE_PRIVATE);
        long revision = prefs.getLong(SETTINGS_REVISION_KEY, 0L);
        prefs.edit().putString(WALLPAPER_CHOICE_KEY, name)
                .putBoolean("pbs_wallpaper_rotation", false)
                .putLong(SETTINGS_REVISION_KEY, revision + 1L).apply();
        marker.delete();
        return true;
    }

'''
if "static boolean consumePbsManagerDrop(Context ctx)" not in s:
    if s.count(marker) != 1:
        raise RuntimeError("Config.load anchor missing")
    s = s.replace(marker, consume + marker, 1)
s = s.replace(marker, marker + "\n        consumePbsManagerDrop(ctx);", 1)
p.write_text(s)

# Config includes both the legacy internal folder and the Manager-writable app-specific folder.
p = JAVA / "Config.java"
old = '''        File pbsWallpaperDir = new File(ctx.getFilesDir(), "pbs-wallpapers");
        List<File> pbsWallpapers = WallpaperRotation.images(pbsWallpaperDir);'''
new = '''        File pbsRoot = dir(ctx);
        if (pbsRoot == null) pbsRoot = ctx.getFilesDir();
        File pbsWallpaperDir = new File(pbsRoot, "pbs-wallpapers");
        if (!pbsWallpaperDir.isDirectory()) pbsWallpaperDir.mkdirs();
        File legacyPbsWallpaperDir = new File(ctx.getFilesDir(), "pbs-wallpapers");
        List<File> pbsWallpapers = new ArrayList<>(WallpaperRotation.images(legacyPbsWallpaperDir));
        for (File candidate : WallpaperRotation.images(pbsWallpaperDir)) {
            boolean duplicate = false;
            for (File existing : pbsWallpapers) {
                if (existing.getName().equals(candidate.getName())) { duplicate = true; break; }
            }
            if (!duplicate) pbsWallpapers.add(candidate);
        }'''
once(p, old, new, "Config external wallpaper directory")

# Poll the marker while Home is visible so a Manager Apply updates the wallpaper without a remote tap.
p = JAVA / "MainActivity.java"
s = p.read_text()
old = "    private final Handler handler = new Handler(Looper.getMainLooper());"
new = '''    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Handler pbsWallpaperHandler = new Handler(Looper.getMainLooper());
    private final Runnable pbsWallpaperPoll = new Runnable() {
        @Override public void run() {
            if (!inFront || isFinishing()) return;
            if (Config.consumePbsManagerDrop(MainActivity.this)) {
                recreate();
                return;
            }
            pbsWallpaperHandler.postDelayed(this, 2500L);
        }
    };'''
once(p, old, new, "MainActivity wallpaper poll fields")

old = '''        inFront = true;
        // A festival that started or ended while Home was in the background: rebuild with or without it.'''
new = '''        inFront = true;
        pbsWallpaperHandler.removeCallbacks(pbsWallpaperPoll);
        if (Config.consumePbsManagerDrop(this)) {
            recreate();
            return;
        }
        pbsWallpaperHandler.postDelayed(pbsWallpaperPoll, 2500L);
        // A festival that started or ended while Home was in the background: rebuild with or without it.'''
once(p, old, new, "MainActivity consume Manager wallpaper on resume")

old = '''        resumed = false;
        inFront = false;
        // No UP reaches a paused Home'''
new = '''        resumed = false;
        inFront = false;
        pbsWallpaperHandler.removeCallbacks(pbsWallpaperPoll);
        // No UP reaches a paused Home'''
once(p, old, new, "MainActivity stop wallpaper poll on pause")

# Launcher release version 3.6.6; package and permanent signing identity stay unchanged.
gradle = ROOT / "launcher/app/build.gradle"
s = gradle.read_text()
s, n1 = re.subn(r"versionCode\s+20\b", "versionCode 21", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.6\.5'", "versionName '3.6.6'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher version bump anchors mismatch: code={n1}, name={n2}")
gradle.write_text(s)

# Fail fast on the handoff and external-storage paths.
checks = {
    "Manager key file read by launcher": "pbs-manager-pixabay-key.txt" in (JAVA / "PbsWallpaperCenter.java").read_text(),
    "Manager wallpaper marker consumed": "consumePbsManagerDrop" in (JAVA / "Config.java").read_text(),
    "Manager-writable external wallpaper directory": 'new File(pbsRoot, "pbs-wallpapers")' in (JAVA / "Config.java").read_text(),
    "Live video renderer retained": "private void showVideo(File file)" in (JAVA / "WallpaperPlayer.java").read_text(),
    "Launcher version bumped": "versionCode 21" in gradle.read_text() and "3.6.6" in gradle.read_text(),
}
for name, ok in checks.items():
    print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()):
    raise SystemExit(1)



# v1.0.9: allow only validated PBS media/key/marker files through the existing
# exported ThemeProvider. Files are created as the Launcher UID, avoiding
# Android/data ownership and shell-access failures on Android 11/14.
p = JAVA / "ThemeFiles.java"
(p).write_text(r'''package com.gathin.tvhome;

import java.util.List;
import java.util.regex.Pattern;

/** The files ThemeProvider may write or delete under Config.dir, by the URI's path segments. */
final class ThemeFiles {
    static final String WALLPAPERS = "wallpapers";
    private static final Pattern IMAGE = Pattern.compile("[A-Za-z0-9_.-]+\\.(jpg|jpeg|png|webp)",
            Pattern.CASE_INSENSITIVE);
    private static final Pattern PBS_MEDIA = Pattern.compile("[A-Za-z0-9_.-]{1,64}\\.(jpg|jpeg|png|webp|mp4)",
            Pattern.CASE_INSENSITIVE);
    private static final Pattern PBS_LICENSE = Pattern.compile("[A-Za-z0-9_.-]{1,64}\\.license\\.txt",
            Pattern.CASE_INSENSITIVE);

    private ThemeFiles() {}

    /** The path relative to the theme directory, or null if the URI is not explicitly allowed. */
    static String path(List<String> segments) {
        if (segments == null) return null;
        if (segments.size() == 1) {
            String name = segments.get(0);
            return Config.FILE_NAME.equals(name) || "wallpaper.jpg".equals(name) || "theme_revision".equals(name)
                    ? name : null;
        }
        if (segments.size() == 2 && WALLPAPERS.equals(segments.get(0))
                && (collectionImage(segments.get(1)) || WallpaperCaptions.FILE_NAME.equals(segments.get(1)))) {
            return WALLPAPERS + "/" + segments.get(1);
        }
        if (segments.size() == 2 && "pbs-wallpapers".equals(segments.get(0))) {
            String name = segments.get(1);
            if (PBS_MEDIA.matcher(name).matches() || PBS_LICENSE.matcher(name).matches()
                    || "pbs-manager-current.txt".equals(name)
                    || "pbs-manager-pixabay-key.txt".equals(name)) {
                return "pbs-wallpapers/" + name;
            }
        }
        return null;
    }

    /** True for "wallpapers" alone: a delete of it clears the collection's images. */
    static boolean isCollection(List<String> segments) {
        return segments != null && segments.size() == 1 && WALLPAPERS.equals(segments.get(0));
    }

    static boolean collectionImage(String name) {
        return name != null && !name.startsWith(".") && IMAGE.matcher(name).matches();
    }
}
''')

gradle = ROOT / "launcher/app/build.gradle"
s = gradle.read_text()
s, n1 = re.subn(r"versionCode\s+21\b", "versionCode 22", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.6\.6'", "versionName '3.6.7'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.9 version bump anchors mismatch: code={n1}, name={n2}")
gradle.write_text(s)

checks = {
    "ThemeProvider accepts PBS image and MP4": "mp4" in (JAVA / "ThemeFiles.java").read_text(),
    "ThemeProvider accepts Manager key": "pbs-manager-pixabay-key.txt" in (JAVA / "ThemeFiles.java").read_text(),
    "ThemeProvider accepts one-shot apply marker": "pbs-manager-current.txt" in (JAVA / "ThemeFiles.java").read_text(),
    "Launcher version 3.6.7": "versionCode 22" in gradle.read_text() and "3.6.7" in gradle.read_text(),
    "Existing live video renderer retained": "private void showVideo(File file)" in (JAVA / "WallpaperPlayer.java").read_text(),
    "Manager marker consumer retained": "consumePbsManagerDrop" in (JAVA / "Config.java").read_text(),
}
for name, ok in checks.items():
    print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()):
    raise SystemExit(1)
