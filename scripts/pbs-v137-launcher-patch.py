from pathlib import Path
import re

root = Path('launcher/app/src/main')
j = root/'java/com/gathin/tvhome'
res = root/'res/layout'

def edit(p, old, new):
    s=p.read_text(); n=s.count(old)
    if n != 1: raise RuntimeError(f'{p}: expected one anchor, got {n}: {old[:150]}')
    p.write_text(s.replace(old,new,1))

payload=Path(__file__).resolve().parent.parent/'payload/PbsCctv.java'
assert payload.is_file()
assert not (j/'PbsCctv.java').exists()
(j/'PbsCctv.java').write_text(payload.read_text())
p=j/'HomeWidgets.java'
edit(p,'    private final View calCard, prayerCard, ballCard, weatherCard, resourceCard, netflixCard;', '''    private final View calCard, prayerCard, ballCard, weatherCard, resourceCard, netflixCard;
    private final PbsCctv.Widget cctv;
    private final View cctvCard;''')
edit(p,'        netflixCard = android.view.LayoutInflater.from(activity).inflate(R.layout.widget_netflix_top10, (android.view.ViewGroup) row, false);', '''        netflixCard = android.view.LayoutInflater.from(activity).inflate(R.layout.widget_netflix_top10, (android.view.ViewGroup) row, false);
        cctv = new PbsCctv.Widget(activity, prefs);
        cctvCard = cctv.card;''')
edit(p,'|| p.getBoolean(PREF_SHOW_NETFLIX, true);','|| p.getBoolean(PREF_SHOW_NETFLIX, true)\n                || p.getBoolean(PbsCctv.ENABLE, false);')
edit(p,'        netflixCard.setVisibility(netflix ? View.VISIBLE : View.GONE);','        netflixCard.setVisibility(netflix ? View.VISIBLE : View.GONE);\n        cctv.refresh();')
edit(p,'View[] allCards = new View[6];','View[] allCards = new View[7];')
edit(p,'        allCards[5] = netflixCard;','        allCards[5] = netflixCard;\n        allCards[6] = cctvCard;')
edit(p,'    void shutdown() {','    void shutdown() {\n        cctv.close();')
# Do not apply WidgetStyle's wallpaper overlay over video. Existing six cards are unchanged.
p=res/'activity_launcher_settings.xml'
anchor='''        <TextView
            android:id="@+id/showNetflixChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />'''
edit(p,anchor,anchor+'''
        <TextView
            android:id="@+id/showCctvChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />
        <TextView
            android:id="@+id/cctvSettingsChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />''')
p=j/'LauncherSettingsActivity.java'
anchor='        cardSwitch(R.id.showNetflixChoice, HomeWidgets.PREF_SHOW_NETFLIX, "Netflix Top 10 Indonesia");'
edit(p,anchor,anchor+'''
        if (!choices.contains(PbsCctv.ENABLE)) choices.edit().putBoolean(PbsCctv.ENABLE, false).apply();
        cardSwitch(R.id.showCctvChoice, PbsCctv.ENABLE, "Kartu CCTV");
        TextView cctvSettings = findViewById(R.id.cctvSettingsChoice);
        cctvSettings.setText("Pengaturan CCTV (PBS CCTV / Yoosee)");
        cctvSettings.setOnClickListener(v -> PbsCctv.settings(this, choices, () -> changed()));''')
p=j/'PbsManagerSettings.java'
anchor='        if (j.has("show_netflix")) e.putBoolean(HomeWidgets.PREF_SHOW_NETFLIX, j.getBoolean("show_netflix"));'
edit(p,anchor,anchor+'''
        if (j.has("show_cctv")) e.putBoolean(PbsCctv.ENABLE, j.getBoolean("show_cctv"));
        if (j.has("cctv_mode")) {
            String mode = j.getString("cctv_mode");
            if (!"hls".equals(mode) && !"p2p".equals(mode) && !"auto".equals(mode)) throw new IllegalArgumentException("Mode CCTV tidak valid.");
            e.putString(PbsCctv.MODE, mode);
        }
        if (j.has("cctv_camera_id")) {
            String camera = j.getString("cctv_camera_id");
            if (!camera.isEmpty() && !PbsCctv.validId(camera)) throw new IllegalArgumentException("Camera ID tidak valid.");
            e.putString(PbsCctv.CAMERA, camera);
        }
        if (j.has("cctv_quality")) {
            String quality = j.getString("cctv_quality");
            if (!"sd".equals(quality) && !"hd".equals(quality)) throw new IllegalArgumentException("Kualitas CCTV tidak valid.");
            e.putString(PbsCctv.QUALITY, quality);
        }
        if (j.has("cctv_auto_preview")) e.putBoolean(PbsCctv.AUTO, j.getBoolean("cctv_auto_preview"));
        if (j.has("cctv_reconnect")) e.putBoolean(PbsCctv.RETRY, j.getBoolean("cctv_reconnect"));''')
anchor='                + "\\nshow_netflix=" + p.getBoolean(HomeWidgets.PREF_SHOW_NETFLIX, true)'
edit(p,anchor,anchor+'''
                + "\\nshow_cctv=" + p.getBoolean(PbsCctv.ENABLE, false)
                + "\\ncctv_mode=" + PbsCctv.mode(p)
                + "\\ncctv_camera_id=" + p.getString(PbsCctv.CAMERA, "")
                + "\\ncctv_quality=" + PbsCctv.quality(p)
                + "\\ncctv_auto_preview=" + p.getBoolean(PbsCctv.AUTO, false)
                + "\\ncctv_reconnect=" + p.getBoolean(PbsCctv.RETRY, true)''')
p=Path('launcher/app/build.gradle')
edit(p,'versionCode 46','versionCode 47')
edit(p,"versionName '3.9.1'","versionName '3.9.2'")
edit(p,'dependencies {', '''dependencies {
    implementation 'androidx.media3:media3-exoplayer:1.3.1'
    implementation 'androidx.media3:media3-exoplayer-hls:1.3.1'
    implementation 'androidx.media3:media3-ui:1.3.1'
    implementation 'androidx.media3:media3-datasource-okhttp:1.3.1'
''')
# Internet permission already required by Netflix/Weather; fail if missing.
assert 'android.permission.INTERNET' in (root/'AndroidManifest.xml').read_text()
print('PBS v137 HLS card and explicit P2P capability gate applied.')
