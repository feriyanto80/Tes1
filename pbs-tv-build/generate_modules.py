from pathlib import Path
import shutil, re
base=Path('donor/launcher')
project=Path('modules')
project.mkdir(exist_ok=True)
for name in ['gradlew','gradle']:
    src=base/name
    if src.is_dir(): shutil.copytree(src,project/name,dirs_exist_ok=True)
    else: shutil.copy2(src,project/name)
(project/'settings.gradle').write_text("pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }\ndependencyResolutionManagement { repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS); repositories { google(); mavenCentral() } }\nrootProject.name='PBS-TV-Modules'\ninclude ':prayer', ':football'\n")
(project/'build.gradle').write_text("plugins { id 'com.android.application' version '8.5.2' apply false }\n")
src=base/'app/src/main/java/com/gathin/tvhome'
hw=(src/'HomeWidgets.java').read_text()
start=hw.index('    static String get(String url)')
end=hw.index('\n    }',start)+len('\n    }')
get=hw[start:end]
common='''package com.gathin.tvhome;
import android.content.Context;
import java.io.File;
final class Config {
    static final String SETTINGS_NAME = "pbs_module_settings";
    static File dir(Context c) { return c.getExternalFilesDir(null); }
}
'''
helper='''package com.gathin.tvhome;
import android.content.Context;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
final class HomeWidgets {
    static final String PREF_LAT="prayer_lat", PREF_LON="prayer_lon", PREF_ELEV="prayer_elev", PREF_NAME="prayer_name";
    static final double DEFAULT_LAT=-6.9175, DEFAULT_LON=107.6191, DEFAULT_ELEV=768;
    static final String DEFAULT_NAME="Kota Bandung";
    static String clean(String s) { return s==null || s.equals("null") ? "" : s.trim(); }
    static void forgetMatches(Context c) { c.getSharedPreferences(Config.SETTINGS_NAME,0).edit().remove("cached_matches").remove("football_error").apply(); }
'''+get+'\n}\n'
ui_common='''package com.gathin.tvhome;
import android.app.*;
import android.content.*;
import android.graphics.Color;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.util.*;
import org.json.*;
public class ModuleActivity extends Activity {
    LinearLayout layout;
    TextView info;
    final Handler handler=new Handler(Looper.getMainLooper());
    void button(String title,Runnable click) {
        Button b=new Button(this); b.setText(title); b.setAllCaps(false);
        layout.addView(b,new LinearLayout.LayoutParams(-1,-2));
        b.setOnClickListener(v->click.run());
    }
    void heading(String text) {
        TextView v=new TextView(this);v.setText(text);v.setTextSize(27);v.setTextColor(Color.WHITE);
        layout.addView(v); }
    void setup(String title) {
        ScrollView scroll=new ScrollView(this);
        layout=new LinearLayout(this);layout.setOrientation(1);layout.setPadding(40,20,40,30);
        layout.setBackgroundColor(0xff102035);scroll.addView(layout);setContentView(scroll);
        heading(title);info=new TextView(this);info.setTextColor(Color.WHITE);info.setTextSize(19);
        layout.addView(info,new LinearLayout.LayoutParams(-1,-2)); }
'''
prayer=ui_common+'''
    @Override public void onCreate(Bundle b) { super.onCreate(b); setup("Jadwal Salat & Adzan");
        button("Pilih lokasi (kode pos)",()->PrayerLocationPicker.show(this,this::refresh));
        button("Mode pengingat azan",()->new AlertDialog.Builder(this).setTitle("Mode azan")
           .setSingleChoiceItems(Adzan.MODES,Adzan.mode(this),(d,n)->{Adzan.prefs(this).edit().putInt(Adzan.PREF_MODE,n).apply();d.dismiss();refresh();}).show());
        button("Waktu salat aktif",()->{boolean[] checked=new boolean[5];String[] names=new String[5];
            for(int i=0;i<5;i++){checked[i]=Adzan.enabled(this,i);names[i]=PrayerTimes.NAMES[PrayerTimes.PRAYERS[i]];}
            new AlertDialog.Builder(this).setTitle("Waktu salat aktif").setMultiChoiceItems(names,checked,(d,i,v)->checked[i]=v)
             .setPositiveButton("Simpan",(d,w)->{for(int i=0;i<5;i++)Adzan.prefs(this).edit().putBoolean(Adzan.PREF_PRAYER+i,checked[i]).apply();refresh();}).setNegativeButton("Batal",null).show();});
        button("Pilih audio azan",()->AdzanPicker.show(this,false,this::refresh));
        button("Pilih audio Subuh",()->AdzanPicker.show(this,true,this::refresh));
        button("Izinkan banner di atas aplikasi",()->{try{startActivity(new Intent(android.provider.Settings.ACTION_MANAGE_OVERLAY_PERMISSION,android.net.Uri.parse("package:"+getPackageName())));}catch(Exception e){Toast.makeText(this,"Buka pengaturan aplikasi TV",0).show();}});
        button("Izin alarm tepat waktu",()->{if(Build.VERSION.SDK_INT>=31)try{startActivity(new Intent(android.provider.Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM,android.net.Uri.parse("package:"+getPackageName())));}catch(Exception e){Toast.makeText(this,"Pengaturan tidak tersedia",0).show();}});
        button("Tes azan",()->Adzan.announce(this,0,Adzan.mode(this)==0?Adzan.CHIME:Adzan.mode(this)));
        button("Hentikan suara",Adzan::stop);
        refresh(); }
    Runnable tick=new Runnable(){public void run(){refresh();handler.postDelayed(this,30000);}};
    @Override public void onResume(){super.onResume();handler.removeCallbacks(tick);tick.run();}
    @Override public void onPause(){handler.removeCallbacks(tick);super.onPause();}
    void refresh(){
        android.content.SharedPreferences p=Adzan.prefs(this);
        double lat=Double.longBitsToDouble(p.getLong(HomeWidgets.PREF_LAT,Double.doubleToLongBits(HomeWidgets.DEFAULT_LAT)));
        double lon=Double.longBitsToDouble(p.getLong(HomeWidgets.PREF_LON,Double.doubleToLongBits(HomeWidgets.DEFAULT_LON)));
        double elev=Double.longBitsToDouble(p.getLong(HomeWidgets.PREF_ELEV,Double.doubleToLongBits(HomeWidgets.DEFAULT_ELEV)));
        ZonedDateTime now=ZonedDateTime.now();
        int[] t=PrayerTimes.adjusted(p,now.toLocalDate(),lat,lon,elev,now.getOffset().getTotalSeconds()/3600.0);
        StringBuilder s=new StringBuilder(PrayerLocationPicker.currentName(this)+"  |  "+now.toLocalDate()+"\\n");
        for(int i:PrayerTimes.PRAYERS){int min=Math.floorMod(t[i],1440);s.append(PrayerTimes.NAMES[i]).append("  ").append(String.format(Locale.ROOT,"%02d:%02d",min/60,min%60)).append("\\n");}
        s.append("Pengingat: ").append(Adzan.MODES[Adzan.mode(this)]).append("  |  Audio: ").append(AdzanPicker.currentName(this,false));
        info.setText(s.toString());Adzan.schedule(this);
    }
}
'''
football=ui_common+'''
    boolean loading=false;
    @Override public void onCreate(Bundle b){super.onCreate(b);setup("Football & Gemini");
        button("Pilih tim favorit",()->TeamPicker.show(this,this::refresh));
        button("Sumber: FotMob",()->{FootballSource.prefs(this).edit().putString(FootballSource.PREF_SOURCE,FootballSource.FOTMOB).apply();HomeWidgets.forgetMatches(this);refresh();});
        button("Sumber: Gemini AI",()->GeminiSetup.manage(this,this::refresh));
        button("Perbarui jadwal dan skor",this::refresh);
        showCache(); }
    void showCache(){String cached=FootballSource.prefs(this).getString("cached_matches","");if(cached.isEmpty())info.setText(FootballSource.teamName(this)+" | "+FootballSource.source(this)+"\\nPilih Perbarui untuk mengambil data.");else render(cached);}
    void refresh(){if(loading)return;loading=true;info.setText("Mengambil data "+FootballSource.teamName(this)+"...");
        final String provider=FootballSource.source(this), teamId=FootballSource.teamId(this), teamName=FootballSource.teamName(this);
        new Thread(()->{try {String data=FootballSource.fetch(this,provider,teamId,teamName);
          runOnUiThread(()->{loading=false;if(isFinishing())return;FootballSource.prefs(this).edit().putString("cached_matches",data).apply();render(data);});
        }catch(Exception e){runOnUiThread(()->{loading=false;if(!isFinishing())info.setText("Gagal mengambil data: "+e.getClass().getSimpleName()+"\\nPeriksa koneksi dan pengaturan sumber.");});}},"football-fetch").start();}
    void render(String data){try {
       JSONArray events=new JSONObject(data).optJSONArray("events");StringBuilder s=new StringBuilder(FootballSource.teamName(this)+"  |  "+FootballSource.source(this)+"\\n");
       if(FootballSource.GEMINI.equals(FootballSource.source(this)))s.append("Data AI; verifikasi dengan sumber resmi.\\n");
       if(events==null||events.length()==0)s.append("Belum ada pertandingan.");
       else {long now=System.currentTimeMillis();int shown=0;for(int i=0;i<events.length()&&shown<15;i++){JSONObject e=events.optJSONObject(i);if(e==null)continue;
        String stamp=e.optString("strTimestamp");String date=stamp;try{Instant at=Instant.parse(stamp);if(at.toEpochMilli()<now-7L*86400000)continue;date=at.atZone(ZoneId.systemDefault()).format(DateTimeFormatter.ofPattern("dd MMM HH:mm"));}catch(Exception ignored){}
        s.append(date).append("  ").append(e.optString("strLeague")).append("\\n").append(e.optString("strHomeTeam")).append(" vs ").append(e.optString("strAwayTeam"));
        if(e.has("intHomeScore"))s.append("  ").append(e.optString("intHomeScore")).append(" - ").append(e.optString("intAwayScore"));
        s.append("\\n\\n");shown++;}if(shown==0)s.append("Belum ada pertandingan terbaru.");}info.setText(s.toString());
       }catch(Exception e){info.setText("Format data pertandingan tidak tersedia.");}}
}
'''
for module,label,caption,accent,files,code,perms in [
 ('prayer','Prayer & Adzan','Jadwal salat','#23684C',['PrayerTimes.java','PrayerLocationPicker.java','Adzan.java','AdzanReceiver.java','AdzanPicker.java'],prayer,['INTERNET','READ_MEDIA_AUDIO','READ_EXTERNAL_STORAGE','SYSTEM_ALERT_WINDOW','SCHEDULE_EXACT_ALARM','RECEIVE_BOOT_COMPLETED']),
 ('football','Football & Gemini','Jadwal dan skor','#275D8A',['FootballSource.java','GeminiSetup.java','TeamPicker.java'],football,['INTERNET'])]:
    m=project/module
    j=m/'src/main/java/com/gathin/tvhome'; j.mkdir(parents=True)
    for f in files: shutil.copy2(src/f,j/f)
    (j/'Config.java').write_text(common)
    (j/'HomeWidgets.java').write_text(helper)
    (j/'ModuleActivity.java').write_text(code)
    res=m/'src/main/res'
    (res/'xml').mkdir(parents=True); (res/'values').mkdir(); (res/'drawable').mkdir()
    from xml.sax.saxutils import escape
    (res/'xml/module_card.xml').write_text('<card spec="1" label="'+escape(label)+'" caption="'+caption+'" accent="'+accent+'"/>')
    (res/'values/strings.xml').write_text('<resources><string name="cancel">Batal</string><string name="football_team_id">165196</string><string name="football_team_name">Persib Bandung</string></resources>')
    for f in ('ic_prayer_sunrise','ic_prayer_sun','ic_prayer_moon'):
        shutil.copy2(base/'app/src/main/res/drawable'/ (f+'.xml'),res/'drawable'/(f+'.xml'))
    (res/'drawable/module_banner.xml').write_text('<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="320dp" android:height="180dp" android:viewportWidth="320" android:viewportHeight="180"><path android:fillColor="'+accent+'" android:pathData="M0,0H320V180H0Z"/><path android:fillColor="#FFFFFF" android:pathData="M115,45H205V135H115Z"/><path android:fillColor="'+accent+'" android:pathData="M145,65H175V115H145Z"/></vector>')
    permission=''.join('<uses-permission android:name="android.permission.'+p+'"'+(' android:maxSdkVersion="32"' if p=='READ_EXTERNAL_STORAGE' else '')+'/>' for p in perms)
    recv='<receiver android:name=".AdzanReceiver" android:exported="false"><intent-filter><action android:name="android.intent.action.BOOT_COMPLETED"/><action android:name="android.intent.action.MY_PACKAGE_REPLACED"/></intent-filter></receiver>' if module=='prayer' else ''
    (m/'src/main/AndroidManifest.xml').write_text('<manifest xmlns:android="http://schemas.android.com/apk/res/android"><uses-feature android:name="android.software.leanback" android:required="false"/><uses-feature android:name="android.hardware.touchscreen" android:required="false"/>'+permission+'<application android:label="'+escape(label)+'" android:icon="@drawable/module_banner" android:banner="@drawable/module_banner" android:theme="@android:style/Theme.Material.NoActionBar" android:allowBackup="false" android:usesCleartextTraffic="false"><activity android:name=".ModuleActivity" android:exported="true" android:screenOrientation="landscape"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LEANBACK_LAUNCHER"/></intent-filter><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="com.gathin.tvhome.category.DOCK_CARD"/></intent-filter><meta-data android:name="com.gathin.tvhome.card" android:resource="@xml/module_card"/></activity>'+recv+'</application></manifest>')
    (m/'build.gradle').write_text("plugins { id 'com.android.application' }\nandroid { namespace 'com.gathin.tvhome'; compileSdk 34; defaultConfig { applicationId 'id.pbsgroup.tv."+module+"'; minSdk 26; targetSdk 34; versionCode 1; versionName '1.0.0' }; buildTypes { release { signingConfig signingConfigs.debug } }; compileOptions { sourceCompatibility JavaVersion.VERSION_17; targetCompatibility JavaVersion.VERSION_17 } }\n")
