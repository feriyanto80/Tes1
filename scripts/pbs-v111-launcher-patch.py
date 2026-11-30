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

# The manager must be able to read a durable acknowledgement after Launcher
# consumes the one-shot apply marker. The ack is not deleted by Launcher.
p = JAVA / "ThemeFiles.java"
s = p.read_text()
once(p,
'''            if (PBS_MEDIA.matcher(name).matches() || PBS_LICENSE.matcher(name).matches()
                    || "pbs-manager-current.txt".equals(name)
                    || "pbs-manager-pixabay-key.txt".equals(name)) {''',
'''            if (PBS_MEDIA.matcher(name).matches() || PBS_LICENSE.matcher(name).matches()
                    || "pbs-manager-current.txt".equals(name)
                    || "pbs-manager-pixabay-key.txt".equals(name)
                    || "pbs-manager-ack.txt".equals(name)) {''',
"ThemeProvider acknowledgement whitelist")

# Commit the selected wallpaper first, then atomically publish an acknowledgement.
# The marker may be deleted immediately after consumption, so Manager must not
# attempt to SHA-256-read that marker after writing it.
p = JAVA / "Config.java"
s = p.read_text()
old = '''        SharedPreferences prefs = ctx.getSharedPreferences(SETTINGS_NAME, Context.MODE_PRIVATE);
        long revision = prefs.getLong(SETTINGS_REVISION_KEY, 0L);
        prefs.edit().putString(WALLPAPER_CHOICE_KEY, name)
                .putBoolean("pbs_wallpaper_rotation", false)
                .putLong(SETTINGS_REVISION_KEY, revision + 1L).apply();
        marker.delete();
        return true;
'''
new = '''        SharedPreferences prefs = ctx.getSharedPreferences(SETTINGS_NAME, Context.MODE_PRIVATE);
        long revision = prefs.getLong(SETTINGS_REVISION_KEY, 0L);
        SharedPreferences.Editor edit = prefs.edit()
                .putString(WALLPAPER_CHOICE_KEY, name)
                .putBoolean("pbs_wallpaper_rotation", false);
        if (!name.equals(prefs.getString(WALLPAPER_CHOICE_KEY, null))) {
            edit.putLong(SETTINGS_REVISION_KEY, revision + 1L);
        }
        if (!edit.commit()) return false;

        // Publish only after the selected asset is committed. Write to a temporary
        // file and rename atomically so Manager never reads a partial acknowledgement.
        File ack = new File(folder, "pbs-manager-ack.txt");
        File ackTemp = new File(folder, "pbs-manager-ack.tmp");
        try (java.io.FileOutputStream out = new java.io.FileOutputStream(ackTemp)) {
            out.write((name + "\\n").getBytes(StandardCharsets.UTF_8));
            out.getFD().sync();
        } catch (Exception failure) {
            ackTemp.delete();
            return false;
        }
        if (ack.exists() && !ack.delete()) {
            ackTemp.delete();
            return false;
        }
        if (!ackTemp.renameTo(ack)) {
            ackTemp.delete();
            return false;
        }
        marker.delete();
        return true;
'''
once(p, old, new, "Config durable wallpaper apply acknowledgement")

# Launcher version is advanced cumulatively; package and signing identity stay unchanged.
gradle = ROOT / "launcher/app/build.gradle"
s = gradle.read_text()
s, n1 = re.subn(r"versionCode\s+22\b", "versionCode 23", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.6\.7'", "versionName '3.6.8'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.11 version bump anchors mismatch: code={n1}, name={n2}")
gradle.write_text(s)

config = (JAVA / "Config.java").read_text()
theme = (JAVA / "ThemeFiles.java").read_text()
rotation = (JAVA / "WallpaperRotation.java").read_text()
player = (JAVA / "WallpaperPlayer.java").read_text()
checks = {
    "ThemeProvider accepts the persistent Manager acknowledgement": '"pbs-manager-ack.txt".equals(name)' in theme,
    "Launcher commits wallpaper selection before acknowledgement": "if (!edit.commit()) return false;" in config,
    "Launcher writes acknowledgement atomically": "ackTemp.renameTo(ack)" in config,
    "MP4 is accepted by the wallpaper collection": 'boolean video = name.endsWith(".mp4");' in rotation,
    "Launcher retains its MP4 background renderer": "private void showVideo(File file)" in player,
    "Launcher accepts MP4 apply markers": 'lower.endsWith(".mp4")' in config,
    "Launcher version 3.6.8": "versionCode 23" in gradle.read_text() and "3.6.8" in gradle.read_text(),
}
for name, ok in checks.items():
    print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()):
    raise SystemExit(1)

print("PBS CleanYourTV v1.0.11 Launcher acknowledgement patch applied.")
