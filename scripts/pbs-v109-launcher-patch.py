from pathlib import Path
import re

ROOT = Path(".")
JAVA = ROOT / "launcher/app/src/main/java/com/gathin/tvhome"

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
