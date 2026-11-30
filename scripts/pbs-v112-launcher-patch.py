from pathlib import Path
import re

ROOT = Path(".")
JAVA = ROOT / "launcher/app/src/main/java/com/gathin/tvhome"
MANIFEST = ROOT / "launcher/app/src/main/AndroidManifest.xml"
GRADLE = ROOT / "launcher/app/build.gradle"

p = JAVA / "ThemeFiles.java"
s = p.read_text()
old = '|| "pbs-manager-ack.txt".equals(name))'
if "pbs-manager-settings.json" not in s:
    if s.count(old) != 1: raise RuntimeError("ThemeFiles PBS allow-list anchor mismatch")
    s = s.replace(old, '|| "pbs-manager-ack.txt".equals(name)\n                    || "pbs-manager-settings.json".equals(name)\n                    || "pbs-manager-settings-ack.txt".equals(name))', 1)
old = 'return Config.FILE_NAME.equals(name) || "wallpaper.jpg".equals(name) || "theme_revision".equals(name)'
if '"adzan.mp3".equals(name)' not in s:
    if s.count(old) != 1: raise RuntimeError("ThemeFiles root allow-list anchor mismatch")
    s = s.replace(old, old + '\n                    || "adzan.mp3".equals(name) || "adzan_subuh.mp3".equals(name)', 1)
p.write_text(s)

settings_java = r'''package com.gathin.tvhome;

import android.content.Context;
import android.content.SharedPreferences;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

/** Applies a validated PBS Manager settings bundle to the launcher's existing preferences. */
final class PbsManagerSettings {
    private static final String DIR = "pbs-wallpapers";
    private static final String PAYLOAD = "pbs-manager-settings.json";
    private static final String ACK = "pbs-manager-settings-ack.txt";
    private PbsManagerSettings() {}

    static String applyPending(Context context) throws Exception {
        File root = Config.dir(context);
        if (root == null) throw new IllegalStateException("Penyimpanan Launcher tidak tersedia.");
        File folder = new File(root, DIR);
        File payload = new File(folder, PAYLOAD);
        if (!payload.isFile()) return null;

        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (FileInputStream in = new FileInputStream(payload)) {
            byte[] chunk = new byte[8192];
            int n;
            while ((n = in.read(chunk)) >= 0) {
                if (buffer.size() + n > 64 * 1024) throw new IllegalArgumentException("Konfigurasi Manager melebihi 64 KB.");
                buffer.write(chunk, 0, n);
            }
        }
        JSONObject j = new JSONObject(new String(buffer.toByteArray(), StandardCharsets.UTF_8));
        String requestId = j.optString("request_id", "");
        if (!requestId.matches("[A-Za-z0-9-]{8,64}")) throw new IllegalArgumentException("ID sinkronisasi tidak valid.");

        SharedPreferences p = context.getSharedPreferences(Config.SETTINGS_NAME, Context.MODE_PRIVATE);
        String incomingKey = j.optString("gemini_key", "").trim();
        boolean clearKey = j.optBoolean("clear_gemini_key", false);
        String requestedSource = j.optString("football_source", FootballSource.source(context));
        String existingKey = p.getString(FootballSource.PREF_GEMINI_KEY, "");
        if (FootballSource.GEMINI.equals(requestedSource) &&
                (clearKey || (incomingKey.isEmpty() && existingKey.isEmpty())))
            throw new IllegalArgumentException("Sumber Gemini dipilih tetapi API key belum tersedia.");

        SharedPreferences.Editor e = p.edit();
        boolean footballChanged = false;
        if (j.has("show_football")) e.putBoolean(HomeWidgets.PREF_SHOW_FOOTBALL, j.getBoolean("show_football"));
        if (j.has("show_prayer")) e.putBoolean(HomeWidgets.PREF_SHOW_PRAYER, j.getBoolean("show_prayer"));

        if (j.has("team_id")) {
            String id = j.optString("team_id", "");
            if (!id.isEmpty() && !id.matches("\\d{1,20}")) throw new IllegalArgumentException("ID tim FotMob tidak valid.");
            if (id.isEmpty()) e.remove(FootballSource.PREF_TEAM_ID); else e.putString(FootballSource.PREF_TEAM_ID, id);
            footballChanged = true;
        }
        if (j.has("team_name")) {
            String name = j.optString("team_name", "").trim();
            if (name.length() > 120) throw new IllegalArgumentException("Nama tim terlalu panjang.");
            if (name.isEmpty()) e.remove(FootballSource.PREF_TEAM_NAME); else e.putString(FootballSource.PREF_TEAM_NAME, name);
            footballChanged = true;
        }
        if (j.has("team_league")) {
            String league = j.optString("team_league", "").trim();
            if (league.length() > 120) throw new IllegalArgumentException("Nama liga terlalu panjang.");
            if (league.isEmpty()) e.remove(FootballSource.PREF_TEAM_LEAGUE); else e.putString(FootballSource.PREF_TEAM_LEAGUE, league);
            footballChanged = true;
        }
        if (j.has("football_source")) {
            if (!FootballSource.FOTMOB.equals(requestedSource) && !FootballSource.GEMINI.equals(requestedSource))
                throw new IllegalArgumentException("Sumber jadwal bola tidak dikenal.");
            e.putString(FootballSource.PREF_SOURCE, requestedSource);
            footballChanged = true;
        }
        if (j.has("gemini_key")) {
            if (!incomingKey.isEmpty() && !incomingKey.matches("[A-Za-z0-9_-]{20,256}"))
                throw new IllegalArgumentException("Gemini API key tidak valid.");
            if (incomingKey.isEmpty()) e.remove(FootballSource.PREF_GEMINI_KEY);
            else e.putString(FootballSource.PREF_GEMINI_KEY, incomingKey);
            footballChanged = true;
        }
        if (j.has("gemini_model")) {
            String model = j.optString("gemini_model", FootballSource.DEFAULT_MODEL);
            if (!model.matches("gemini-[A-Za-z0-9.\\-]{3,80}")) throw new IllegalArgumentException("Model Gemini tidak valid.");
            e.putString(FootballSource.PREF_GEMINI_MODEL, model);
            footballChanged = true;
        }
        if (clearKey) {
            e.remove(FootballSource.PREF_GEMINI_KEY);
            e.remove(FootballSource.PREF_GEMINI_MODEL);
            e.putString(FootballSource.PREF_SOURCE, FootballSource.FOTMOB);
            footballChanged = true;
        }

        if (j.has("prayer_name")) {
            String name = j.optString("prayer_name", "").trim();
            if (name.length() > 120) throw new IllegalArgumentException("Nama lokasi sholat terlalu panjang.");
            if (!name.isEmpty()) e.putString(HomeWidgets.PREF_NAME, name);
        }
        if (j.has("prayer_lat") || j.has("prayer_lon")) {
            if (!j.has("prayer_lat") || !j.has("prayer_lon")) throw new IllegalArgumentException("Latitude dan longitude harus diisi bersama.");
            double lat = j.getDouble("prayer_lat"), lon = j.getDouble("prayer_lon");
            double elev = j.optDouble("prayer_elev", 0);
            if (!Double.isFinite(lat) || lat < -90 || lat > 90 || !Double.isFinite(lon) || lon < -180 || lon > 180)
                throw new IllegalArgumentException("Koordinat lokasi sholat di luar rentang.");
            if (!Double.isFinite(elev) || elev < -500 || elev > 9000) throw new IllegalArgumentException("Elevasi lokasi tidak valid.");
            e.putLong(HomeWidgets.PREF_LAT, Double.doubleToLongBits(lat));
            e.putLong(HomeWidgets.PREF_LON, Double.doubleToLongBits(lon));
            e.putLong(HomeWidgets.PREF_ELEV, Double.doubleToLongBits(elev));
        }

        String[] offsetKeys = {"prayer_offset_subuh", "prayer_offset_dzuhur", "prayer_offset_ashar",
                "prayer_offset_maghrib", "prayer_offset_isya"};
        for (int i = 0; i < offsetKeys.length; i++) {
            String key = "prayer_offset_" + i;
            if (j.has(key)) {
                int value = j.getInt(key);
                if (value < -PrayerTimes.MAX_OFFSET || value > PrayerTimes.MAX_OFFSET)
                    throw new IllegalArgumentException("Koreksi waktu sholat maksimal +/-30 menit.");
                e.putInt(offsetKeys[i], value);
            }
        }
        if (j.has("adzan_mode")) {
            int mode = j.getInt("adzan_mode");
            if (mode < Adzan.OFF || mode > Adzan.SOUND) throw new IllegalArgumentException("Mode adzan tidak valid.");
            e.putInt(Adzan.PREF_MODE, mode);
        }
        for (int i = 0; i < 5; i++) {
            String key = "adzan_prayer_" + i;
            if (j.has(key)) e.putBoolean(Adzan.PREF_PRAYER + i, j.getBoolean(key));
        }

        if (!e.commit()) throw new IllegalStateException("Launcher gagal menyimpan pengaturan Manager.");
        if (footballChanged) HomeWidgets.forgetMatches(context);
        Adzan.schedule(context);
        long revision = p.getLong(Config.SETTINGS_REVISION_KEY, 0L) + 1L;
        if (!p.edit().putLong(Config.SETTINGS_REVISION_KEY, revision).commit())
            throw new IllegalStateException("Revision Launcher gagal diperbarui.");

        File ack = new File(folder, ACK);
        try (FileOutputStream out = new FileOutputStream(ack, false)) {
            out.write(requestId.getBytes(StandardCharsets.UTF_8));
            out.getFD().sync();
        }
        if (!payload.delete()) payload.deleteOnExit();
        return requestId;
    }
}
'''
if (JAVA / "PbsManagerSettings.java").exists(): raise RuntimeError("PbsManagerSettings.java already exists")
(JAVA / "PbsManagerSettings.java").write_text(settings_java)

receiver_java = r'''package com.gathin.tvhome;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Protected ADB-only entry point for the paired PBS Manager. */
public final class PbsManagerSettingsReceiver extends BroadcastReceiver {
    public static final String ACTION = "com.gathin.tvhome.PBS_MANAGER_SETTINGS";
    @Override public void onReceive(Context context, Intent intent) {
        if (intent == null || !ACTION.equals(intent.getAction())) return;
        try {
            String requestId = PbsManagerSettings.applyPending(context.getApplicationContext());
            if (requestId == null) {
                setResultCode(0);
                setResultData("NO_PENDING_SETTINGS");
                return;
            }
            setResultCode(1);
            setResultData(requestId);
            Intent home = new Intent(context, MainActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            context.startActivity(home);
        } catch (Exception e) {
            android.util.Log.e("PBSManagerSettings", "Could not apply Manager settings", e);
            setResultCode(0);
            setResultData(e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()));
        }
    }
}
'''
if (JAVA / "PbsManagerSettingsReceiver.java").exists(): raise RuntimeError("PbsManagerSettingsReceiver.java already exists")
(JAVA / "PbsManagerSettingsReceiver.java").write_text(receiver_java)

manifest = MANIFEST.read_text()
anchor = '''        <receiver
            android:name=".GuardConfig"
            android:exported="true"
            android:permission="android.permission.WRITE_SECURE_SETTINGS">'''
if ".PbsManagerSettingsReceiver" not in manifest:
    if manifest.count(anchor) != 1: raise RuntimeError("Launcher manifest receiver insertion anchor mismatch")
    block = '''        <receiver
            android:name=".PbsManagerSettingsReceiver"
            android:exported="true"
            android:permission="android.permission.WRITE_SECURE_SETTINGS">
            <intent-filter>
                <action android:name="com.gathin.tvhome.PBS_MANAGER_SETTINGS" />
            </intent-filter>
        </receiver>
'''
    MANIFEST.write_text(manifest.replace(anchor, block + anchor, 1))

gradle = GRADLE.read_text()
gradle, n1 = re.subn(r"versionCode\s+23\b", "versionCode 24", gradle, count=1)
gradle, n2 = re.subn(r"versionName\s+'3\.6\.8'", "versionName '3.6.9'", gradle, count=1)
if n1 != 1 or n2 != 1: raise RuntimeError(f"Launcher v1.0.12 version bump mismatch: code={n1}, name={n2}")
GRADLE.write_text(gradle)

checks = {
    "Manager settings payload and acknowledgement allowed": "pbs-manager-settings.json" in (JAVA / "ThemeFiles.java").read_text() and "pbs-manager-settings-ack.txt" in (JAVA / "ThemeFiles.java").read_text(),
    "Both adzan audio slots allowed": '"adzan.mp3".equals(name)' in (JAVA / "ThemeFiles.java").read_text() and '"adzan_subuh.mp3".equals(name)' in (JAVA / "ThemeFiles.java").read_text(),
    "Manager settings importer validates and commits": (JAVA / "PbsManagerSettings.java").is_file() and "applyPending" in (JAVA / "PbsManagerSettings.java").read_text() and "commit()" in (JAVA / "PbsManagerSettings.java").read_text(),
    "Protected receiver requires WRITE_SECURE_SETTINGS": ".PbsManagerSettingsReceiver" in MANIFEST.read_text() and "android.permission.WRITE_SECURE_SETTINGS" in MANIFEST.read_text(),
    "Football, prayer, adzan and Gemini keys imported": all(x in (JAVA / "PbsManagerSettings.java").read_text() for x in ("show_football", "show_prayer", "prayer_lat", "adzan_mode", "gemini_key")),
    "Launcher version 3.6.9": "versionCode 24" in GRADLE.read_text() and "3.6.9" in GRADLE.read_text(),
}
for name, ok in checks.items(): print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()): raise SystemExit(1)
print("PBS CleanYourTV v1.0.12 Launcher settings receiver patch applied.")
