from pathlib import Path
import re
import xml.etree.ElementTree as ET

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
R = Path("launcher/app/src/main/res")
XML = R / "layout/activity_main.xml"
DETAIL_XML = R / "layout/skin_prayer_detail.xml"
GRADLE = Path("launcher/app/build.gradle")

def edit(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

def replace_simple_linear_card(source, view_id, replacement):
    marker = f'android:id="@+id/{view_id}"'
    if source.count(marker) != 1:
        raise RuntimeError(f"{view_id}: expected one XML id, found {source.count(marker)}")
    pos = source.index(marker)
    start = source.rfind("<LinearLayout", 0, pos)
    end = source.find("</LinearLayout>", pos)
    if start < 0 or end < 0:
        raise RuntimeError(f"{view_id}: cannot locate LinearLayout boundaries")
    end += len("</LinearLayout>")
    # The v1.0.21 weather/resource cards are flat LinearLayouts; replace only their
    # own outer element before introducing the new nested card contents.
    return source[:start] + replacement + source[end:]

# ---------------------------------------------------------------------------
# 1. Netflix becomes an ordinary dashboard card. It contains only the film
#    artwork and rank badge; the existing 1..5 Widgets-in-a-Row preference
#    determines its slot and card dimensions.
# ---------------------------------------------------------------------------
s = XML.read_text()
weather_xml = r'''            <LinearLayout
                android:id="@+id/weatherCard"
                android:layout_width="0dp"
                android:layout_height="match_parent"
                android:layout_weight="1"
                android:background="@drawable/widget_card_bg"
                android:orientation="vertical"
                android:paddingStart="12dp"
                android:paddingEnd="12dp"
                android:paddingTop="9dp"
                android:paddingBottom="7dp">
                <TextView
                    android:id="@+id/weatherPlace"
                    style="@style/WidgetKicker"
                    android:text="CUACA HARI INI"
                    android:textSize="10sp" />
                <LinearLayout
                    android:layout_width="match_parent"
                    android:layout_height="0dp"
                    android:layout_weight="1"
                    android:gravity="center_vertical"
                    android:orientation="horizontal">
                    <ImageView
                        android:id="@+id/weatherIcon"
                        android:layout_width="42dp"
                        android:layout_height="42dp"
                        android:layout_marginEnd="8dp"
                        android:scaleType="fitCenter"
                        android:src="@drawable/ic_weather_cloud"
                        android:contentDescription="Ikon cuaca" />
                    <LinearLayout
                        android:layout_width="0dp"
                        android:layout_height="wrap_content"
                        android:layout_weight="1"
                        android:orientation="vertical">
                        <TextView
                            android:id="@+id/weatherTemp"
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:singleLine="true"
                            android:text="--°"
                            android:textColor="#FFFFFFFF"
                            android:textSize="25sp"
                            android:fontFamily="@string/font_medium" />
                        <TextView
                            android:id="@+id/weatherCondition"
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:singleLine="true"
                            android:ellipsize="end"
                            android:text="Memuat cuaca..."
                            android:textColor="#FFFFFFFF"
                            android:textSize="11sp"
                            android:fontFamily="@string/font_medium" />
                    </LinearLayout>
                </LinearLayout>
                <TextView
                    android:id="@+id/weatherMeta"
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:singleLine="true"
                    android:ellipsize="end"
                    android:text="Min --° · Maks --° · RH --%"
                    android:textColor="#D9FFFFFF"
                    android:textSize="9sp"
                    android:fontFamily="@string/font_regular" />
                <TextView
                    android:id="@+id/weatherUpdated"
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:singleLine="true"
                    android:text="Weather data by Open-Meteo.com"
                    android:textColor="#AFFFFFFF"
                    android:textSize="7sp"
                    android:fontFamily="@string/font_regular" />
            </LinearLayout>'''
s = replace_simple_linear_card(s, "weatherCard", weather_xml)

resource_xml = r'''            <LinearLayout
                android:id="@+id/resourceCard"
                android:layout_width="0dp"
                android:layout_height="match_parent"
                android:layout_weight="1"
                android:background="@drawable/widget_card_bg"
                android:orientation="vertical"
                android:paddingStart="8dp"
                android:paddingEnd="8dp"
                android:paddingTop="9dp"
                android:paddingBottom="8dp">
                <TextView
                    android:id="@+id/resourceTitle"
                    style="@style/WidgetKicker"
                    android:text="RESOURCE CENTER"
                    android:textSize="10sp" />
                <LinearLayout
                    android:id="@+id/resourceMetrics"
                    android:layout_width="match_parent"
                    android:layout_height="0dp"
                    android:layout_weight="1"
                    android:gravity="center_vertical"
                    android:orientation="horizontal">
                    <LinearLayout
                        android:layout_width="0dp"
                        android:layout_height="match_parent"
                        android:layout_weight="1"
                        android:gravity="center"
                        android:orientation="vertical"
                        android:paddingStart="2dp"
                        android:paddingEnd="2dp">
                        <ImageView
                            android:layout_width="19dp"
                            android:layout_height="19dp"
                            android:src="@drawable/ic_resource_cpu"
                            android:tint="#00D9C8"
                            android:contentDescription="CPU" />
                        <TextView
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:gravity="center"
                            android:singleLine="true"
                            android:text="CPU"
                            android:textColor="#DFFFFFFF"
                            android:textSize="8sp" />
                        <TextView
                            android:id="@+id/resourceCpuValue"
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:gravity="center"
                            android:singleLine="true"
                            android:text="--%"
                            android:textColor="#FFFFFFFF"
                            android:textSize="10sp"
                            android:textStyle="bold" />
                        <ProgressBar
                            android:id="@+id/resourceCpuBar"
                            style="?android:attr/progressBarStyleHorizontal"
                            android:layout_width="match_parent"
                            android:layout_height="4dp"
                            android:layout_marginTop="4dp"
                            android:max="100"
                            android:progress="0"
                            android:progressTint="#00D9C8"
                            android:progressBackgroundTint="#3B4656"
                            android:indeterminate="false" />
                    </LinearLayout>
                    <LinearLayout
                        android:layout_width="0dp"
                        android:layout_height="match_parent"
                        android:layout_weight="1"
                        android:gravity="center"
                        android:orientation="vertical"
                        android:paddingStart="2dp"
                        android:paddingEnd="2dp">
                        <ImageView
                            android:layout_width="19dp"
                            android:layout_height="19dp"
                            android:src="@drawable/ic_resource_ram"
                            android:tint="#B56BFF"
                            android:contentDescription="RAM" />
                        <TextView
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:gravity="center"
                            android:singleLine="true"
                            android:text="RAM"
                            android:textColor="#DFFFFFFF"
                            android:textSize="8sp" />
                        <TextView
                            android:id="@+id/resourceRamValue"
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:gravity="center"
                            android:singleLine="true"
                            android:text="--%"
                            android:textColor="#FFFFFFFF"
                            android:textSize="10sp"
                            android:textStyle="bold" />
                        <ProgressBar
                            android:id="@+id/resourceRamBar"
                            style="?android:attr/progressBarStyleHorizontal"
                            android:layout_width="match_parent"
                            android:layout_height="4dp"
                            android:layout_marginTop="4dp"
                            android:max="100"
                            android:progress="0"
                            android:progressTint="#B56BFF"
                            android:progressBackgroundTint="#3B4656"
                            android:indeterminate="false" />
                    </LinearLayout>
                    <LinearLayout
                        android:layout_width="0dp"
                        android:layout_height="match_parent"
                        android:layout_weight="1"
                        android:gravity="center"
                        android:orientation="vertical"
                        android:paddingStart="2dp"
                        android:paddingEnd="2dp">
                        <ImageView
                            android:layout_width="19dp"
                            android:layout_height="19dp"
                            android:src="@drawable/ic_resource_thermometer"
                            android:tint="#FF815E"
                            android:contentDescription="Suhu" />
                        <TextView
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:gravity="center"
                            android:singleLine="true"
                            android:text="Suhu"
                            android:textColor="#DFFFFFFF"
                            android:textSize="8sp" />
                        <TextView
                            android:id="@+id/resourceTempValue"
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:gravity="center"
                            android:singleLine="true"
                            android:text="--°C"
                            android:textColor="#FFFFFFFF"
                            android:textSize="10sp"
                            android:textStyle="bold" />
                        <ProgressBar
                            android:id="@+id/resourceTempBar"
                            style="?android:attr/progressBarStyleHorizontal"
                            android:layout_width="match_parent"
                            android:layout_height="4dp"
                            android:layout_marginTop="4dp"
                            android:max="100"
                            android:progress="0"
                            android:progressTint="#FF815E"
                            android:progressBackgroundTint="#3B4656"
                            android:indeterminate="false" />
                    </LinearLayout>
                    <LinearLayout
                        android:layout_width="0dp"
                        android:layout_height="match_parent"
                        android:layout_weight="1"
                        android:gravity="center"
                        android:orientation="vertical"
                        android:paddingStart="2dp"
                        android:paddingEnd="2dp">
                        <ImageView
                            android:layout_width="19dp"
                            android:layout_height="19dp"
                            android:src="@drawable/ic_resource_storage"
                            android:tint="#35B9FF"
                            android:contentDescription="Storage" />
                        <TextView
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:gravity="center"
                            android:singleLine="true"
                            android:text="Storage"
                            android:textColor="#DFFFFFFF"
                            android:textSize="8sp" />
                        <TextView
                            android:id="@+id/resourceStorageValue"
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:gravity="center"
                            android:singleLine="true"
                            android:text="--%"
                            android:textColor="#FFFFFFFF"
                            android:textSize="10sp"
                            android:textStyle="bold" />
                        <ProgressBar
                            android:id="@+id/resourceStorageBar"
                            style="?android:attr/progressBarStyleHorizontal"
                            android:layout_width="match_parent"
                            android:layout_height="4dp"
                            android:layout_marginTop="4dp"
                            android:max="100"
                            android:progress="0"
                            android:progressTint="#35B9FF"
                            android:progressBackgroundTint="#3B4656"
                            android:indeterminate="false" />
                    </LinearLayout>
                </LinearLayout>
            </LinearLayout>'''
s = replace_simple_linear_card(s, "resourceCard", resource_xml)
XML.write_text(s)

# Netflix tile: same dashboard card dimensions; poster fills the card and rank is
# the only text overlay. No synopsis, film title, pager or separate feature row.
(R / "layout/widget_netflix_top10.xml").write_text(r'''<?xml version="1.0" encoding="utf-8"?>
<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/netflixCard"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_card_bg"
    android:clipToOutline="true">

    <FrameLayout
        android:id="@+id/netflixContent"
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:clipToOutline="true">

        <ImageView
            android:id="@+id/netflixPoster"
            android:layout_width="match_parent"
            android:layout_height="match_parent"
            android:scaleType="centerCrop"
            android:src="@drawable/badge_placeholder"
            android:contentDescription="Poster Netflix Top 10 Indonesia" />

        <View
            android:layout_width="match_parent"
            android:layout_height="48dp"
            android:layout_gravity="bottom"
            android:background="@drawable/netflix_poster_scrim" />

        <TextView
            android:id="@+id/netflixRank"
            android:layout_width="wrap_content"
            android:layout_height="30dp"
            android:layout_gravity="bottom|start"
            android:layout_marginStart="8dp"
            android:layout_marginBottom="8dp"
            android:background="@drawable/netflix_rank_bg"
            android:gravity="center"
            android:minWidth="42dp"
            android:paddingStart="10dp"
            android:paddingEnd="10dp"
            android:text="#1"
            android:textColor="#FFFFFFFF"
            android:textSize="16sp"
            android:textStyle="bold"
            android:fontFamily="@string/font_medium" />
    </FrameLayout>
</FrameLayout>
''')

(R / "drawable/netflix_rank_bg.xml").write_text(r'''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#FFE50914" />
    <corners android:radius="8dp" />
</shape>
''')
(R / "drawable/netflix_poster_scrim.xml").write_text(r'''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <gradient android:angle="90" android:startColor="#00000000" android:endColor="#D9000000" />
</shape>
''')

# ---------------------------------------------------------------------------
# 2. Vector assets for weather, CPU, RAM, temperature and storage indicators.
# ---------------------------------------------------------------------------
vectors = {
"ic_weather_cloud.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="48dp" android:height="48dp" android:viewportWidth="48" android:viewportHeight="48">
    <path android:fillColor="#FFEAF6FF" android:pathData="M38,22.2C36.9,15.9 31.4,11 24.8,11c-5.7,0 -10.6,3.6 -12.5,8.7C6.9,20.2 3,24.4 3,29.5 3,35 7.5,39.5 13,39.5h24c5,0 9,-4 9,-9 0,-4.7 -3.5,-8.5 -8,-8.3z"/>
</vector>''',
"ic_weather_sun.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="48dp" android:height="48dp" android:viewportWidth="48" android:viewportHeight="48">
    <path android:fillColor="#FFFFC94A" android:pathData="M22,2h4v7h-4zM22,39h4v7h-4zM2,22h7v4H2zM39,22h7v4h-7zM7.2,10l2.8,-2.8 5,5 -2.8,2.8zM33,36.8l2.8,-2.8 5,5 -2.8,2.8zM34,12.2l5,-5 2.8,2.8 -5,5zM7.2,37l5,-5 2.8,2.8 -5,5zM24,12a12,12 0,1 0,0 24a12,12 0,1 0,0 -24z"/>
</vector>''',
"ic_weather_partly_cloudy.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="48dp" android:height="48dp" android:viewportWidth="48" android:viewportHeight="48">
    <path android:fillColor="#FFFFC94A" android:pathData="M30,3v5h-3V3zM43,16h-5v-3h5zM39.5,5.5l2.1,2.1 -3.5,3.5 -2.1,-2.1zM18,16a9,9 0,1 1,18 0a9,9 0,1 1,-18 0z"/>
    <path android:fillColor="#FFEAF6FF" android:pathData="M35.5,23.5C34.5,18.7 30.2,15 25,15c-4.5,0 -8.4,2.8 -9.9,6.8C9.5,21.8 5,26.1 5,31.5 5,37 9.5,41.5 15,41.5h21c4.4,0 8,-3.6 8,-8 0,-4.3 -3.4,-7.8 -7.5,-8z"/>
</vector>''',
"ic_weather_rain.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="48dp" android:height="48dp" android:viewportWidth="48" android:viewportHeight="48">
    <path android:fillColor="#FFEAF6FF" android:pathData="M37,20C35.9,14.8 31.3,11 25.8,11c-4.7,0 -8.8,2.9 -10.4,7.1C9.5,18.3 5,22.6 5,28c0,5.2 4.3,9.5 9.5,9.5h21c4.7,0 8.5,-3.8 8.5,-8.5 0,-4.8 -3.9,-8.8 -8.5,-9z"/>
    <path android:fillColor="#FF4BB8FF" android:pathData="M15,37l-2,6h3l2,-6zM25,37l-2,6h3l2,-6zM35,37l-2,6h3l2,-6z"/>
</vector>''',
"ic_resource_cpu.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#FFFFFFFF" android:pathData="M8,8h8v8H8zM10,10v4h4v-4zM9,1h2v4H9zM13,1h2v4h-2zM9,19h2v4H9zM13,19h2v4h-2zM1,9h4v2H1zM1,13h4v2H1zM19,9h4v2h-4zM19,13h4v2h-4z"/>
</vector>''',
"ic_resource_ram.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#FFFFFFFF" android:pathData="M2,6h20v12H2zM4,8v8h2V8zM8,8v8h2V8zM12,8v8h2V8zM16,8v8h2V8zM20,8v8h-1V8zM5,3h2v3H5zM11,3h2v3h-2zM17,3h2v3h-2zM5,18h2v3H5zM11,18h2v3h-2zM17,18h2v3h-2z"/>
</vector>''',
"ic_resource_thermometer.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#FFFFFFFF" android:pathData="M14,14.76V5a4,4 0,0 0,-8 0v9.76a6,6 0,1 0,8 0zM10,3a2,2 0,0 1,2 2v10.7l0.8,0.6a4,4 0,1 1,-5.6 0l0.8,-0.6V5a2,2 0,0 1,2 -2zM9,7h2v9.2a2.5,2.5 0,1 1,-2 0z"/>
</vector>''',
"ic_resource_storage.xml": r'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#FFFFFFFF" android:pathData="M12,2C6.5,2 2,3.8 2,6v12c0,2.2 4.5,4 10,4s10,-1.8 10,-4V6c0,-2.2 -4.5,-4 -10,-4zM12,4c4.7,0 8,1.4 8,2s-3.3,2 -8,2 -8,-1.4 -8,-2 3.3,-2 8,-2zM4,9.1c2,1.1 5,1.6 8,1.6s6,-0.5 8,-1.6V12c0,0.6 -3.3,2 -8,2s-8,-1.4 -8,-2zM4,15.1c2,1.1 5,1.6 8,1.6s6,-0.5 8,-1.6V18c0,0.6 -3.3,2 -8,2s-8,-1.4 -8,-2z"/>
</vector>'''
}
for name, content in vectors.items():
    (R / "drawable" / name).write_text(content)

# ---------------------------------------------------------------------------
# 3. HomeWidgets bindings and rendering.
# ---------------------------------------------------------------------------
p = J / "HomeWidgets.java"
edit(p,
'''    private final TextView resourceCpu, resourceRam, resourceThermal, resourceProcess;
''',
"",
"remove legacy Resource Center text fields")

edit(p,
'''    private static final int NETFLIX_HEIGHT_DP = 176;
''',
"",
"remove obsolete full-width Netflix height")

edit(p,
'''    private final View calCard, prayerCard, ballCard, weatherCard, resourceCard, netflixCard;
    private final View calDetail, netflixContent;
    private final TextView headerWeather, netflixRank, netflixTitle, netflixBrief, netflixPager;
    private final android.widget.ImageView netflixPoster;''',
'''    private final View calCard, prayerCard, ballCard, weatherCard, resourceCard, netflixCard;
    private final View calDetail, netflixContent;
    private final TextView headerWeather, netflixRank;
    private final android.widget.ImageView netflixPoster, weatherIcon;
    private final TextView resourceCpuValue, resourceRamValue, resourceTempValue, resourceStorageValue;
    private final android.widget.ProgressBar resourceCpuBar, resourceRamBar, resourceTempBar, resourceStorageBar;''',
"bind compact Netflix, weather and Resource Center views")

edit(p,
'''        netflixTitle = netflixCard.findViewById(R.id.netflixTitle);
        netflixBrief = netflixCard.findViewById(R.id.netflixBrief);
        netflixPager = netflixCard.findViewById(R.id.netflixPager);
        weatherPlace = row.findViewById(R.id.weatherPlace);''',
'''        weatherPlace = row.findViewById(R.id.weatherPlace);
        weatherIcon = row.findViewById(R.id.weatherIcon);
        if (weatherIcon != null) weatherIcon.setImageResource(R.drawable.ic_weather_cloud);''',
"remove Netflix text bindings and initialize weather icon")

edit(p,
'''        resourceCpu = row.findViewById(R.id.resourceCpu);
        resourceRam = row.findViewById(R.id.resourceRam);
        resourceThermal = row.findViewById(R.id.resourceThermal);
        resourceProcess = row.findViewById(R.id.resourceProcess);''',
'''        resourceCpuValue = row.findViewById(R.id.resourceCpuValue);
        resourceRamValue = row.findViewById(R.id.resourceRamValue);
        resourceTempValue = row.findViewById(R.id.resourceTempValue);
        resourceStorageValue = row.findViewById(R.id.resourceStorageValue);
        resourceCpuBar = row.findViewById(R.id.resourceCpuBar);
        resourceRamBar = row.findViewById(R.id.resourceRamBar);
        resourceTempBar = row.findViewById(R.id.resourceTempBar);
        resourceStorageBar = row.findViewById(R.id.resourceStorageBar);''',
"bind four Resource Center metrics and progress bars")

edit(p,
'''            weatherCondition.setText(weatherLabel(code));''',
'''            weatherCondition.setText(weatherLabel(code));
            if (weatherIcon != null) weatherIcon.setImageResource(weatherIconFor(code));''',
"render weather icon from current Open-Meteo condition")

weather_method_anchor = '''    private static String weatherLabel(int code) {'''
weather_icon_method = '''    private static int weatherIconFor(int code) {
        if (code == 0) return R.drawable.ic_weather_sun;
        if (code == 1) return R.drawable.ic_weather_partly_cloudy;
        if (code == 2 || code == 3 || code == 45 || code == 48) return R.drawable.ic_weather_cloud;
        if (code >= 95) return R.drawable.ic_weather_rain;
        if (code >= 51) return R.drawable.ic_weather_rain;
        return R.drawable.ic_weather_partly_cloudy;
    }

'''
edit(p, weather_method_anchor, weather_icon_method + weather_method_anchor,
     "add Open-Meteo icon mapping")

home = p.read_text()
start = home.index("    private void updateResourceCenter() {")
end = home.index("    private int readSystemCpuPercent()", start)
resource_methods = r'''    private void updateResourceCenter() {
        int cpu = readSystemCpuPercent();
        if (cpu < 0) cpu = readProcessCpuPercent();

        android.app.ActivityManager.MemoryInfo memory = new android.app.ActivityManager.MemoryInfo();
        android.app.ActivityManager am = (android.app.ActivityManager)
                activity.getSystemService(Context.ACTIVITY_SERVICE);
        if (am != null) am.getMemoryInfo(memory);
        long ramTotal = Math.max(0L, memory.totalMem);
        long ramUsed = Math.max(0L, ramTotal - Math.max(0L, memory.availMem));
        int ram = percent(ramUsed, ramTotal);

        float temperature = readTemperatureC();
        int storage = readStoragePercent();

        resourceCpuValue.setText(cpu < 0 ? "--%" : cpu + "%");
        resourceRamValue.setText(ram < 0 ? "--%" : ram + "%");
        resourceTempValue.setText(temperature < 0 ? "--°C" : Math.round(temperature) + "°C");
        resourceStorageValue.setText(storage < 0 ? "--%" : storage + "%");

        resourceCpuBar.setProgress(Math.max(0, cpu));
        resourceRamBar.setProgress(Math.max(0, ram));
        resourceTempBar.setProgress(temperature < 0 ? 0 : Math.max(0, Math.min(100, Math.round(temperature))));
        resourceStorageBar.setProgress(Math.max(0, storage));
    }

    private static int percent(long used, long total) {
        if (total <= 0L) return -1;
        return (int) Math.max(0, Math.min(100, Math.round(100.0 * used / total)));
    }

    private int readStoragePercent() {
        try {
            android.os.StatFs stat = new android.os.StatFs(android.os.Environment.getDataDirectory().getAbsolutePath());
            long total = stat.getTotalBytes();
            long free = stat.getAvailableBytes();
            return percent(Math.max(0L, total - free), total);
        } catch (Exception e) {
            android.util.Log.w("PBS_WIDGETS", "Storage usage unavailable", e);
            return -1;
        }
    }

    private float readTemperatureC() {
        // Prefer the Android hardware-properties service where the TV vendor exposes it.
        if (android.os.Build.VERSION.SDK_INT >= 24) {
            try {
                android.os.HardwarePropertiesManager hardware =
                        (android.os.HardwarePropertiesManager) activity.getSystemService(Context.HARDWARE_PROPERTIES_SERVICE);
                if (hardware != null) {
                    float best = -1f;
                    float[] values = hardware.getDeviceTemperatures(
                            android.os.HardwarePropertiesManager.DEVICE_TEMPERATURE_CPU,
                            android.os.HardwarePropertiesManager.TEMPERATURE_CURRENT);
                    if (values != null) for (float value : values)
                        if (Float.isFinite(value) && value >= 20f && value <= 110f) best = Math.max(best, value);
                    if (best >= 0f) return best;
                }
            } catch (Exception e) {
                android.util.Log.d("PBS_WIDGETS", "Hardware temperature service unavailable", e);
            }
        }

        float best = -1f;
        int bestScore = -1;
        for (int i = 0; i < 32; i++) {
            java.io.File zone = new java.io.File("/sys/class/thermal/thermal_zone" + i);
            java.io.File typeFile = new java.io.File(zone, "type");
            java.io.File tempFile = new java.io.File(zone, "temp");
            if (!tempFile.isFile() || !tempFile.canRead()) continue;
            String type = "";
            try (java.io.BufferedReader reader = new java.io.BufferedReader(new java.io.FileReader(typeFile))) {
                type = reader.readLine();
            } catch (Exception ignored) { }
            String normalized = type == null ? "" : type.toLowerCase(java.util.Locale.ROOT);
            if (normalized.contains("battery") || normalized.contains("charger")
                    || normalized.contains("usb") || normalized.contains("ambient")) continue;
            try (java.io.BufferedReader reader = new java.io.BufferedReader(new java.io.FileReader(tempFile))) {
                String raw = reader.readLine();
                if (raw == null) continue;
                float value = Float.parseFloat(raw.trim());
                if (value > 1000f) value /= 1000f;
                if (!Float.isFinite(value) || value < 20f || value > 110f) continue;
                int score = normalized.contains("cpu") || normalized.contains("soc")
                        || normalized.contains("gpu") || normalized.contains("ap") ? 2 : 1;
                if (score > bestScore || (score == bestScore && value > best)) {
                    best = value;
                    bestScore = score;
                }
            } catch (Exception ignored) { }
        }
        return best;
    }

'''
p.write_text(home[:start] + resource_methods + home[end:])

# Netflix no-data state and display: poster + rank only; do not request synopses.
edit(p,
'''                    if (netflixEntries.isEmpty()) {
                        netflixTitle.setText("Top 10 belum tersedia");
                        netflixBrief.setText("Data Netflix Indonesia belum dapat dimuat. Periksa koneksi internet TV.");
                        netflixPager.setText("SUMBER: NETFLIX TUDUM");
                    }''',
'''                    if (netflixEntries.isEmpty()) {
                        netflixRank.setText("—");
                        netflixPoster.setImageResource(R.drawable.badge_placeholder);
                    }''',
"remove Netflix synopsis and pager fallback")

home = p.read_text()
pattern = re.compile(r"    private void showNetflixEntry\(int index\) \{.*?\n    \}\n\n    private void fetchNetflixBriefIfNeeded\(NetflixEntry entry\) \{.*?\n    \}\n\n    private java.util.List<NetflixEntry> loadNetflixCache", re.S)
replacement = r'''    private void showNetflixEntry(int index) {
        if (netflixEntries.isEmpty()) return;
        netflixIndex = Math.max(0, Math.min(index, netflixEntries.size() - 1));
        NetflixEntry entry = netflixEntries.get(netflixIndex);
        Runnable bind = () -> {
            netflixRank.setText("#" + entry.rank);
            Badges.show(netflixPoster, entry.posterUrl, io, main, true);
        };
        netflixContent.animate().cancel();
        netflixContent.animate().alpha(0f).setDuration(170).withEndAction(() -> {
            bind.run();
            netflixContent.animate().alpha(1f).setDuration(220).start();
        }).start();
    }

    private java.util.List<NetflixEntry> loadNetflixCache'''
home, n = pattern.subn(replacement, home, count=1)
if n != 1:
    raise RuntimeError(f"Netflix poster-only renderer replacement mismatch: {n}")
p.write_text(home)

# ---------------------------------------------------------------------------
# 4. One responsive six-card layout. Keep each card in the same per-row slot;
#    a lone final Netflix card never stretches to full-screen width. Detail
#    prayer mode gets its full 198dp content height instead of being clipped.
# ---------------------------------------------------------------------------
home = p.read_text()
pattern = re.compile(r'    private String lastStyleKey = "";\n    private String lastArrangementKey = "";\n.*?    private void arrangeCards\(\) \{.*?\n    \}', re.S)
replacement = r'''    private String lastStyleKey = "";
    private String lastArrangementKey = "";

    private int cardHeightDp(View card) {
        if (card == prayerCard) {
            return prayerSkinOf(activity, prefs) == 1 ? DETAIL_DP : ROW_DP;
        }
        if (card == ballCard) {
            return ballSkinOf(prefs) == 1 ? FULL_DP : ROW_DP;
        }
        return ROW_DP;
    }

    private void arrangeCards() {
        android.widget.LinearLayout container = (android.widget.LinearLayout) row;
        container.setOrientation(android.widget.LinearLayout.VERTICAL);
        container.setGravity(android.view.Gravity.START | android.view.Gravity.TOP);
        container.setClipChildren(false);
        container.setClipToPadding(false);

        String order = orderOf(prefs);
        View[] allCards = new View[6];
        for (int i = 0; i < 3; i++) {
            char c = order.charAt(i);
            allCards[i] = c == 'p' ? prayerCard : c == 'k' ? calCard : ballCard;
        }
        allCards[3] = weatherCard;
        allCards[4] = resourceCard;
        allCards[5] = netflixCard;

        java.util.ArrayList<View> visible = new java.util.ArrayList<>();
        StringBuilder mask = new StringBuilder();
        for (View card : allCards) {
            boolean show = card != null && card.getVisibility() == View.VISIBLE;
            mask.append(show ? '1' : '0');
            if (show) visible.add(card);
        }

        int perRow = Math.max(1, Math.min(5, prefs.getInt(PREF_WIDGETS_PER_ROW, 3)));
        boolean stretch = prefs.getBoolean(PREF_STRETCH, true);
        boolean sameHeight = prefs.getBoolean(PREF_SAME_HEIGHT, true);
        int align = Math.max(0, Math.min(2, prefs.getInt(PREF_ALIGN, 0)));
        int gap = Math.round(14 * density);
        int rowGap = Math.round(10 * density);
        int rowWidth = container.getWidth() > 0 ? container.getWidth()
                : activity.getResources().getDisplayMetrics().widthPixels - Math.round(132 * density);
        rowWidth = Math.max(1, rowWidth - container.getPaddingLeft() - container.getPaddingRight());
        int rowCount = (visible.size() + perRow - 1) / perRow;

        int sharedHeightDp = ROW_DP;
        if (sameHeight) {
            for (View card : visible) sharedHeightDp = Math.max(sharedHeightDp, cardHeightDp(card));
        }
        int[] rowHeights = new int[rowCount];
        int targetHeight = 0;
        for (int rowIndex = 0; rowIndex < rowCount; rowIndex++) {
            int start = rowIndex * perRow;
            int end = Math.min(visible.size(), start + perRow);
            int maxDp = sameHeight ? sharedHeightDp : ROW_DP;
            if (!sameHeight) {
                for (int i = start; i < end; i++) maxDp = Math.max(maxDp, cardHeightDp(visible.get(i)));
            }
            rowHeights[rowIndex] = Math.max(1, Math.round(maxDp * density));
            targetHeight += rowHeights[rowIndex];
            if (rowIndex > 0) targetHeight += rowGap;
        }

        String layoutKey = order + "|" + mask + "|" + perRow + "|" + stretch + "|" + align
                + "|" + rowWidth + "|" + sameHeight + "|" + sharedHeightDp
                + "|" + prayerSkinOf(activity, prefs) + "|" + ballSkinOf(prefs)
                + "|" + java.util.Arrays.toString(rowHeights);
        android.view.ViewGroup.LayoutParams current = container.getLayoutParams();
        if (layoutKey.equals(lastArrangementKey) && current != null
                && current.height == targetHeight && container.getChildCount() == rowCount) return;

        container.removeAllViews();
        for (View card : allCards) {
            if (card != null && card.getParent() instanceof android.view.ViewGroup)
                ((android.view.ViewGroup) card.getParent()).removeView(card);
        }

        if (visible.isEmpty()) {
            container.setVisibility(View.GONE);
            android.view.ViewGroup.LayoutParams empty = container.getLayoutParams();
            if (empty != null && empty.height != 0) {
                empty.height = 0;
                container.setLayoutParams(empty);
            }
            lastArrangementKey = layoutKey;
            container.requestLayout();
            return;
        }

        container.setVisibility(View.VISIBLE);
        android.view.ViewGroup.LayoutParams rootParams = container.getLayoutParams();
        if (rootParams != null && rootParams.height != targetHeight) {
            rootParams.height = targetHeight;
            container.setLayoutParams(rootParams);
        }

        int fixedWidth = Math.max(1, (rowWidth - (perRow - 1) * gap) / perRow);
        for (int rowIndex = 0; rowIndex < rowCount; rowIndex++) {
            int start = rowIndex * perRow;
            int end = Math.min(visible.size(), start + perRow);
            int count = end - start;
            int lineHeight = rowHeights[rowIndex];
            boolean stretchLine = stretch && count == perRow && count > 1;
            int gravity = stretchLine ? android.view.Gravity.START
                    : align == 0 ? android.view.Gravity.START
                    : align == 1 ? android.view.Gravity.CENTER_HORIZONTAL : android.view.Gravity.END;

            android.widget.LinearLayout line = new android.widget.LinearLayout(activity);
            line.setOrientation(android.widget.LinearLayout.HORIZONTAL);
            line.setBaselineAligned(false);
            line.setGravity(gravity | android.view.Gravity.TOP);
            line.setClipChildren(false);
            line.setClipToPadding(false);
            android.widget.LinearLayout.LayoutParams lineParams =
                    new android.widget.LinearLayout.LayoutParams(
                            android.view.ViewGroup.LayoutParams.MATCH_PARENT, lineHeight);
            if (rowIndex > 0) lineParams.topMargin = rowGap;
            container.addView(line, lineParams);

            for (int i = start; i < end; i++) {
                View card = visible.get(i);
                int height = sameHeight ? lineHeight : Math.round(cardHeightDp(card) * density);
                android.widget.LinearLayout.LayoutParams cardParams = stretchLine
                        ? new android.widget.LinearLayout.LayoutParams(0, height, 1f)
                        : new android.widget.LinearLayout.LayoutParams(fixedWidth, height);
                if (i > start) cardParams.setMarginStart(gap);
                line.addView(card, cardParams);
            }
        }

        lastArrangementKey = layoutKey;
        container.requestLayout();
        android.util.Log.i("PBS_WIDGETS", "Home widgets: visible=" + visible.size()
                + ", perRow=" + perRow + ", rows=" + rowCount
                + ", sameHeight=" + sameHeight + ", heightPx=" + targetHeight);
    }'''
home, n = pattern.subn(replacement, home, count=1)
if n != 1:
    raise RuntimeError(f"Adaptive six-card arrangement replacement mismatch: {n}")
p.write_text(home)

# ---------------------------------------------------------------------------
# 5. Prayer Detail header and countdown remain visible above the large timer.
# ---------------------------------------------------------------------------
edit(DETAIL_XML,
'''        <TextView
            android:id="@+id/detailNextName"
            android:layout_width="0dp"
            android:layout_height="match_parent"
            android:layout_weight="1"
            android:ellipsize="end"
            android:singleLine="true"
            android:textColor="#FFFFFFFF"
            android:textSize="11sp"
            android:textStyle="bold" />''',
'''        <TextView
            android:id="@+id/detailNextName"
            android:layout_width="0dp"
            android:layout_height="match_parent"
            android:layout_weight="1"
            android:ellipsize="end"
            android:singleLine="true"
            android:includeFontPadding="false"
            android:gravity="center_vertical"
            android:textColor="#FF66E8D5"
            android:textSize="11sp"
            android:fontFamily="@string/font_medium"
            android:textStyle="bold" />''',
"make next-prayer label clearly visible")
edit(DETAIL_XML,
'''        android:layout_height="18dp"
        android:gravity="center_vertical"
        android:textColor="#FF66E8D5"
        android:textSize="12sp"
        android:textStyle="bold" />''',
'''        android:layout_height="20dp"
        android:gravity="center_vertical"
        android:includeFontPadding="false"
        android:textColor="#FF66E8D5"
        android:textSize="13sp"
        android:fontFamily="@string/font_medium"
        android:textStyle="bold" />''',
"give prayer countdown readable height and size")

# ---------------------------------------------------------------------------
# 6. Launcher package version and regression gates.
# ---------------------------------------------------------------------------
s = GRADLE.read_text()
s, n1 = re.subn(r"versionCode\s+44\b", "versionCode 45", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.8\.9'", "versionName '3.9.0'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.35 version bump mismatch: code={n1}, name={n2}")
GRADLE.write_text(s)

home = (J / "HomeWidgets.java").read_text()
netflix = (R / "layout/widget_netflix_top10.xml").read_text()
main_xml = XML.read_text()
resource = main_xml
weather = main_xml[main_xml.index('android:id="@+id/weatherCard"'):main_xml.index('android:id="@+id/weatherCard"')+2600]
checks = {
    "Netflix is a sixth normal dashboard card": "View[] allCards = new View[6]" in home and "allCards[5] = netflixCard" in home,
    "Netflix obeys Widgets in a Row 1..5": "PREF_WIDGETS_PER_ROW, 3" in home and "Math.min(5" in home,
    "Netflix lone final tile keeps normal slot width": "boolean stretchLine = stretch && count == perRow && count > 1" in home,
    "Netflix contains poster and rank only": all(x in netflix for x in ("netflixPoster", "netflixRank")) and all(x not in netflix for x in ("netflixTitle", "netflixBrief", "netflixPager")),
    "Netflix synopsis fetch is no longer called": "fetchNetflixBriefIfNeeded(entry)" not in home,
    "Detail prayer height is included in dashboard layout": "prayerSkinOf(activity, prefs) == 1 ? DETAIL_DP : ROW_DP" in home,
    "Prayer label is visible above countdown": "detailNextName" in DETAIL_XML.read_text() and "text(root, \"detailNextName\", nextName + \" berikutnya\")" in home,
    "Weather card has a real icon": "weatherIcon" in weather and "weatherIconFor(code)" in home,
    "Resource Center has CPU RAM temperature and storage": all(x in resource for x in ("resourceCpuValue", "resourceRamValue", "resourceTempValue", "resourceStorageValue")),
    "Resource Center has four progress bars": all(x in resource for x in ("resourceCpuBar", "resourceRamBar", "resourceTempBar", "resourceStorageBar")),
    "Storage and hardware temperature are read without fabricated values": "readStoragePercent()" in home and "readTemperatureC()" in home and '"--°C"' in home,
    "Launcher v3.9.0": "versionCode 45" in GRADLE.read_text() and "versionName '3.9.0'" in GRADLE.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.35 adaptive widget card patch checks failed")

# Parse all touched Android XML files before handing them to AAPT/Gradle.
for path in [XML, DETAIL_XML, R / "layout/widget_netflix_top10.xml",
             R / "drawable/netflix_rank_bg.xml", R / "drawable/netflix_poster_scrim.xml"]:
    ET.parse(path)
for name in vectors:
    ET.parse(R / "drawable" / name)
print("PASS: all modified Android XML resources parse successfully.")
print("PBS CleanYourTV v1.0.35 adaptive widget cards, prayer fit, weather icon and Resource Center applied.")
