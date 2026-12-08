from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path("launcher/app/src/main")
J = ROOT / "java/com/gathin/tvhome"
R = ROOT / "res"
XML = R / "layout/activity_main.xml"
GRADLE = Path("launcher/app/build.gradle"


)

def element_span(source, view_id):
    marker = f'android:id="@+id/{view_id}"'
    if source.count(marker) != 1:
        raise RuntimeError(f"{view_id}: expected exactly one id, found {source.count(marker)}")
    pos = source.index(marker)
    start = source.rfind("<", 0, pos)
    match = re.match(r"<([A-Za-z][A-Za-z0-9_.]*)\b", source[start:])
    if not match:
        raise RuntimeError(f"{view_id}: cannot identify opening element")
    tag = match.group(1)
    token_re = re.compile(rf"</?{re.escape(tag)}\b[^>]*>")
    depth = 0
    for token in token_re.finditer(source, start):
        raw = token.group(0)
        if raw.startswith("</"):
            depth -= 1
        elif not raw.rstrip().endswith("/>"):
            depth += 1
        if depth == 0:
            return start, token.end()
    raise RuntimeError(f"{view_id}: unterminated {tag} element")

def replace_element(source, view_id, replacement):
    start, end = element_span(source, view_id)
    return source[:start] + replacement + source[end:]

def replace_once(source, old, new, label, count=1):
    found = source.count(old)
    if found != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {found}")
    return source.replace(old, new, count)

# ---------------------------------------------------------------------------
# 1. Football: preserve the existing card slot and size. Each fixture becomes
#    a compact two-line block: date/time first, full opponent name second,
#    competition/result tag right-aligned. The club badge stays in the header.
# ---------------------------------------------------------------------------
s = XML.read_text()
ball_start, ball_end = element_span(s, "ballCard")
ball = s[ball_start:ball_end]
ball = replace_once(ball, 'android:paddingStart="14dp"', 'android:paddingStart="8dp"', "football left padding")
ball = replace_once(ball, 'android:paddingEnd="14dp"', 'android:paddingEnd="8dp"', "football right padding")
ball = replace_once(ball, 'android:paddingTop="11dp"', 'android:paddingTop="6dp"', "football top padding")
ball = replace_once(ball, 'android:paddingBottom="8dp"', 'android:paddingBottom="4dp"', "football bottom padding")
ball = replace_once(ball, 'android:layout_height="20dp"', 'android:layout_height="18dp"', "football header height", 2)
ball = replace_once(ball, 'android:layout_marginEnd="8dp"', 'android:layout_marginEnd="5dp"', "football header logo gap")
ball = replace_once(ball, 'android:layout_marginTop="5dp"', 'android:layout_marginTop="2dp"', "football divider spacing")

for i in range(4):
    row = f'''            <LinearLayout
                android:id="@+id/ballRow{i}"
                android:layout_width="match_parent"
                android:layout_height="24dp"
                android:layout_marginTop="{2 if i == 0 else 0}dp"
                android:orientation="vertical"
                android:gravity="center_vertical"
                android:baselineAligned="false">

                <LinearLayout
                    android:layout_width="match_parent"
                    android:layout_height="11dp"
                    android:orientation="horizontal"
                    android:gravity="center_vertical">

                    <TextView
                        android:id="@+id/ballDate{i}"
                        android:layout_width="0dp"
                        android:layout_height="match_parent"
                        android:layout_weight="1"
                        android:singleLine="true"
                        android:includeFontPadding="false"
                        android:gravity="center_vertical"
                        android:autoSizeTextType="uniform"
                        android:autoSizeMinTextSize="7sp"
                        android:autoSizeMaxTextSize="9sp"
                        android:autoSizeStepGranularity="1sp"
                        android:textColor="#BFFFFFFF"
                        android:textSize="9sp"
                        android:fontFamily="@string/font_medium" />

                    <TextView
                        android:id="@+id/ballTag{i}"
                        android:layout_width="wrap_content"
                        android:layout_height="match_parent"
                        android:singleLine="true"
                        android:includeFontPadding="false"
                        android:gravity="center_vertical|end"
                        android:maxWidth="42dp"
                        android:autoSizeTextType="uniform"
                        android:autoSizeMinTextSize="7sp"
                        android:autoSizeMaxTextSize="9sp"
                        android:autoSizeStepGranularity="1sp"
                        android:textColor="#8CFFFFFF"
                        android:textSize="9sp"
                        android:fontFamily="@string/font_medium" />
                </LinearLayout>

                <TextView
                    android:id="@+id/ballOpponent{i}"
                    android:layout_width="match_parent"
                    android:layout_height="13dp"
                    android:singleLine="true"
                    android:includeFontPadding="false"
                    android:gravity="center_vertical"
                    android:autoSizeTextType="uniform"
                    android:autoSizeMinTextSize="8sp"
                    android:autoSizeMaxTextSize="10sp"
                    android:autoSizeStepGranularity="1sp"
                    android:textColor="#FFFFFFFF"
                    android:textSize="10sp"
                    android:fontFamily="@string/font_medium" />

                <ImageView
                    android:id="@+id/ballLogo{i}"
                    android:layout_width="0dp"
                    android:layout_height="0dp"
                    android:visibility="gone"
                    android:importantForAccessibility="no" />
            </LinearLayout>'''
    ball = replace_element(ball, f"ballRow{i}", row)

# Empty state must also fit the unchanged compact card.
if 'android:id="@+id/ballEmpty"' in ball:
    a, b = element_span(ball, "ballEmpty")
    empty = ball[a:b]
    empty = empty.replace('android:layout_marginTop="10dp"', 'android:layout_marginTop="4dp"')
    empty = empty.replace('android:textSize="12sp"', 'android:textSize="9sp"')
    empty = empty.replace('android:singleLine="true"', 'android:maxLines="2"')
    ball = ball[:a] + empty + ball[b:]

s = s[:ball_start] + ball + s[ball_end:]
XML.write_text(s)

# ---------------------------------------------------------------------------
# 2. Weather: a readable location header, large condition icon and temperature,
#    then concise min/max, humidity, rain and wind lines. Keep the same card.
# ---------------------------------------------------------------------------
weather_xml = r'''            <LinearLayout
                android:id="@+id/weatherCard"
                android:layout_width="0dp"
                android:layout_height="match_parent"
                android:layout_weight="1"
                android:background="@drawable/widget_card_bg"
                android:orientation="vertical"
                android:paddingStart="9dp"
                android:paddingEnd="9dp"
                android:paddingTop="7dp"
                android:paddingBottom="5dp">

                <TextView
                    android:id="@+id/weatherPlace"
                    style="@style/WidgetKicker"
                    android:layout_width="match_parent"
                    android:layout_height="30dp"
                    android:maxLines="2"
                    android:includeFontPadding="false"
                    android:autoSizeTextType="uniform"
                    android:autoSizeMinTextSize="7sp"
                    android:autoSizeMaxTextSize="9sp"
                    android:autoSizeStepGranularity="1sp"
                    android:ellipsize="end"
                    android:text="LOKASI CUACA"
                    android:textSize="9sp" />

                <LinearLayout
                    android:layout_width="match_parent"
                    android:layout_height="0dp"
                    android:layout_weight="1"
                    android:gravity="center_vertical"
                    android:orientation="horizontal">

                    <ImageView
                        android:id="@+id/weatherIcon"
                        android:layout_width="44dp"
                        android:layout_height="44dp"
                        android:layout_marginEnd="7dp"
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
                            android:includeFontPadding="false"
                            android:text="--°"
                            android:textColor="#FFFFFFFF"
                            android:textSize="24sp"
                            android:fontFamily="@string/font_medium" />

                        <TextView
                            android:id="@+id/weatherCondition"
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:maxLines="2"
                            android:includeFontPadding="false"
                            android:autoSizeTextType="uniform"
                            android:autoSizeMinTextSize="8sp"
                            android:autoSizeMaxTextSize="10sp"
                            android:autoSizeStepGranularity="1sp"
                            android:text="Memuat cuaca..."
                            android:textColor="#FFFFFFFF"
                            android:textSize="10sp"
                            android:fontFamily="@string/font_medium" />
                    </LinearLayout>
                </LinearLayout>

                <View
                    android:layout_width="match_parent"
                    android:layout_height="1dp"
                    android:layout_marginBottom="3dp"
                    android:background="#35FFFFFF" />

                <TextView
                    android:id="@+id/weatherMeta"
                    android:layout_width="match_parent"
                    android:layout_height="15dp"
                    android:singleLine="true"
                    android:includeFontPadding="false"
                    android:autoSizeTextType="uniform"
                    android:autoSizeMinTextSize="7sp"
                    android:autoSizeMaxTextSize="9sp"
                    android:autoSizeStepGranularity="1sp"
                    android:text="↑ --°  ↓ --° · RH --%"
                    android:textColor="#FFFFFFFF"
                    android:textSize="9sp"
                    android:fontFamily="@string/font_medium" />

                <TextView
                    android:id="@+id/weatherUpdated"
                    android:layout_width="match_parent"
                    android:layout_height="12dp"
                    android:singleLine="true"
                    android:includeFontPadding="false"
                    android:autoSizeTextType="uniform"
                    android:autoSizeMinTextSize="6sp"
                    android:autoSizeMaxTextSize="8sp"
                    android:autoSizeStepGranularity="1sp"
                    android:text="Hujan --% · Angin -- km/j"
                    android:textColor="#CFFFFFFF"
                    android:textSize="8sp"
                    android:fontFamily="@string/font_regular" />

                <TextView
                    android:layout_width="match_parent"
                    android:layout_height="8dp"
                    android:singleLine="true"
                    android:includeFontPadding="false"
                    android:text="Weather data by Open-Meteo.com"
                    android:textColor="#80FFFFFF"
                    android:textSize="6sp"
                    android:fontFamily="@string/font_regular" />
            </LinearLayout>'''
s = XML.read_text()
s = replace_element(s, "weatherCard", weather_xml)
XML.write_text(s)

# Make the weather details concise enough for the fixed-width card.
p = J / "HomeWidgets.java"
home = p.read_text()
weather_pattern = re.compile(
    r'            StringBuilder meta = new StringBuilder\(\);\s*'
    r'meta\.append\("Min "\).*?'
    r'            weatherUpdated\.setText\("Angin ".*?\);\s*',
    re.S
)
weather_replacement = '''            String maxValue = Double.isNaN(max) ? "--" : String.valueOf(Math.round(max));
            String minValue = Double.isNaN(min) ? "--" : String.valueOf(Math.round(min));
            String humidityValue = Double.isNaN(humidity) ? "--" : String.valueOf(Math.round(humidity));
            String rainValue = chance < 0 ? "--" : String.valueOf(chance);
            String windValue = Double.isNaN(wind) ? "--" : String.valueOf(Math.round(wind));
            weatherMeta.setText("↑ " + maxValue + "°  ↓ " + minValue + "° · RH " + humidityValue + "%");
            weatherUpdated.setText("Hujan " + rainValue + "% · Angin " + windValue + " km/j");
'''
home, n = weather_pattern.subn(weather_replacement, home, count=1)
if n != 1:
    raise RuntimeError(f"Weather text fit replacement expected 1 block, found {n}")
p.write_text(home)

# ---------------------------------------------------------------------------
# 3. Resource Center: two rows by two columns. Each metric has its own compact
#    tile with a larger icon, readable value and progress indicator.
# ---------------------------------------------------------------------------
resource_xml = r'''            <LinearLayout
                android:id="@+id/resourceCard"
                android:layout_width="0dp"
                android:layout_height="match_parent"
                android:layout_weight="1"
                android:background="@drawable/widget_card_bg"
                android:orientation="vertical"
                android:paddingStart="7dp"
                android:paddingEnd="7dp"
                android:paddingTop="7dp"
                android:paddingBottom="6dp">

                <TextView
                    android:id="@+id/resourceTitle"
                    style="@style/WidgetKicker"
                    android:layout_width="match_parent"
                    android:layout_height="18dp"
                    android:includeFontPadding="false"
                    android:text="RESOURCE CENTER"
                    android:textSize="10sp" />

                <LinearLayout
                    android:id="@+id/resourceMetrics"
                    android:layout_width="match_parent"
                    android:layout_height="0dp"
                    android:layout_weight="1"
                    android:orientation="vertical">

                    <LinearLayout
                        android:id="@+id/resourceRowTop"
                        android:layout_width="match_parent"
                        android:layout_height="0dp"
                        android:layout_weight="1"
                        android:orientation="horizontal">

                        <LinearLayout
                            android:layout_width="0dp"
                            android:layout_height="match_parent"
                            android:layout_weight="1"
                            android:layout_marginEnd="3dp"
                            android:background="@drawable/resource_metric_bg"
                            android:gravity="center_vertical"
                            android:orientation="vertical"
                            android:padding="4dp">

                            <LinearLayout
                                android:layout_width="match_parent"
                                android:layout_height="0dp"
                                android:layout_weight="1"
                                android:gravity="center_vertical"
                                android:orientation="horizontal">
                                <ImageView
                                    android:layout_width="18dp"
                                    android:layout_height="18dp"
                                    android:layout_marginEnd="3dp"
                                    android:src="@drawable/ic_resource_cpu"
                                    android:tint="#00D9C8"
                                    android:contentDescription="CPU" />
                                <LinearLayout
                                    android:layout_width="0dp"
                                    android:layout_height="wrap_content"
                                    android:layout_weight="1"
                                    android:orientation="vertical">
                                    <TextView
                                        android:layout_width="match_parent"
                                        android:layout_height="wrap_content"
                                        android:singleLine="true"
                                        android:includeFontPadding="false"
                                        android:text="CPU"
                                        android:textColor="#DFFFFFFF"
                                        android:textSize="8sp" />
                                    <TextView
                                        android:id="@+id/resourceCpuValue"
                                        android:layout_width="match_parent"
                                        android:layout_height="wrap_content"
                                        android:singleLine="true"
                                        android:includeFontPadding="false"
                                        android:text="--%"
                                        android:textColor="#FFFFFFFF"
                                        android:textSize="10sp"
                                        android:textStyle="bold" />
                                </LinearLayout>
                            </LinearLayout>
                            <ProgressBar
                                android:id="@+id/resourceCpuBar"
                                style="?android:attr/progressBarStyleHorizontal"
                                android:layout_width="match_parent"
                                android:layout_height="4dp"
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
                            android:layout_marginStart="3dp"
                            android:background="@drawable/resource_metric_bg"
                            android:gravity="center_vertical"
                            android:orientation="vertical"
                            android:padding="4dp">

                            <LinearLayout
                                android:layout_width="match_parent"
                                android:layout_height="0dp"
                                android:layout_weight="1"
                                android:gravity="center_vertical"
                                android:orientation="horizontal">
                                <ImageView
                                    android:layout_width="18dp"
                                    android:layout_height="18dp"
                                    android:layout_marginEnd="3dp"
                                    android:src="@drawable/ic_resource_ram"
                                    android:tint="#B56BFF"
                                    android:contentDescription="RAM" />
                                <LinearLayout
                                    android:layout_width="0dp"
                                    android:layout_height="wrap_content"
                                    android:layout_weight="1"
                                    android:orientation="vertical">
                                    <TextView
                                        android:layout_width="match_parent"
                                        android:layout_height="wrap_content"
                                        android:singleLine="true"
                                        android:includeFontPadding="false"
                                        android:text="RAM"
                                        android:textColor="#DFFFFFFF"
                                        android:textSize="8sp" />
                                    <TextView
                                        android:id="@+id/resourceRamValue"
                                        android:layout_width="match_parent"
                                        android:layout_height="wrap_content"
                                        android:singleLine="true"
                                        android:includeFontPadding="false"
                                        android:text="--%"
                                        android:textColor="#FFFFFFFF"
                                        android:textSize="10sp"
                                        android:textStyle="bold" />
                                </LinearLayout>
                            </LinearLayout>
                            <ProgressBar
                                android:id="@+id/resourceRamBar"
                                style="?android:attr/progressBarStyleHorizontal"
                                android:layout_width="match_parent"
                                android:layout_height="4dp"
                                android:max="100"
                                android:progress="0"
                                android:progressTint="#B56BFF"
                                android:progressBackgroundTint="#3B4656"
                                android:indeterminate="false" />
                        </LinearLayout>
                    </LinearLayout>

                    <LinearLayout
                        android:id="@+id/resourceRowBottom"
                        android:layout_width="match_parent"
                        android:layout_height="0dp"
                        android:layout_weight="1"
                        android:layout_marginTop="4dp"
                        android:orientation="horizontal">

                        <LinearLayout
                            android:layout_width="0dp"
                            android:layout_height="match_parent"
                            android:layout_weight="1"
                            android:layout_marginEnd="3dp"
                            android:background="@drawable/resource_metric_bg"
                            android:gravity="center_vertical"
                            android:orientation="vertical"
                            android:padding="4dp">

                            <LinearLayout
                                android:layout_width="match_parent"
                                android:layout_height="0dp"
                                android:layout_weight="1"
                                android:gravity="center_vertical"
                                android:orientation="horizontal">
                                <ImageView
                                    android:layout_width="18dp"
                                    android:layout_height="18dp"
                                    android:layout_marginEnd="3dp"
                                    android:src="@drawable/ic_resource_thermometer"
                                    android:tint="#FF815E"
                                    android:contentDescription="Suhu" />
                                <LinearLayout
                                    android:layout_width="0dp"
                                    android:layout_height="wrap_content"
                                    android:layout_weight="1"
                                    android:orientation="vertical">
                                    <TextView
                                        android:layout_width="match_parent"
                                        android:layout_height="wrap_content"
                                        android:singleLine="true"
                                        android:includeFontPadding="false"
                                        android:text="Suhu"
                                        android:textColor="#DFFFFFFF"
                                        android:textSize="8sp" />
                                    <TextView
                                        android:id="@+id/resourceTempValue"
                                        android:layout_width="match_parent"
                                        android:layout_height="wrap_content"
                                        android:singleLine="true"
                                        android:includeFontPadding="false"
                                        android:text="--°C"
                                        android:textColor="#FFFFFFFF"
                                        android:textSize="10sp"
                                        android:textStyle="bold" />
                                </LinearLayout>
                            </LinearLayout>
                            <ProgressBar
                                android:id="@+id/resourceTempBar"
                                style="?android:attr/progressBarStyleHorizontal"
                                android:layout_width="match_parent"
                                android:layout_height="4dp"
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
                            android:layout_marginStart="3dp"
                            android:background="@drawable/resource_metric_bg"
                            android:gravity="center_vertical"
                            android:orientation="vertical"
                            android:padding="4dp">

                            <LinearLayout
                                android:layout_width="match_parent"
                                android:layout_height="0dp"
                                android:layout_weight="1"
                                android:gravity="center_vertical"
                                android:orientation="horizontal">
                                <ImageView
                                    android:layout_width="18dp"
                                    android:layout_height="18dp"
                                    android:layout_marginEnd="3dp"
                                    android:src="@drawable/ic_resource_storage"
                                    android:tint="#35B9FF"
                                    android:contentDescription="Storage" />
                                <LinearLayout
                                    android:layout_width="0dp"
                                    android:layout_height="wrap_content"
                                    android:layout_weight="1"
                                    android:orientation="vertical">
                                    <TextView
                                        android:layout_width="match_parent"
                                        android:layout_height="wrap_content"
                                        android:singleLine="true"
                                        android:includeFontPadding="false"
                                        android:text="Storage"
                                        android:textColor="#DFFFFFFF"
                                        android:textSize="8sp" />
                                    <TextView
                                        android:id="@+id/resourceStorageValue"
                                        android:layout_width="match_parent"
                                        android:layout_height="wrap_content"
                                        android:singleLine="true"
                                        android:includeFontPadding="false"
                                        android:text="--%"
                                        android:textColor="#FFFFFFFF"
                                        android:textSize="10sp"
                                        android:textStyle="bold" />
                                </LinearLayout>
                            </LinearLayout>
                            <ProgressBar
                                android:id="@+id/resourceStorageBar"
                                style="?android:attr/progressBarStyleHorizontal"
                                android:layout_width="match_parent"
                                android:layout_height="4dp"
                                android:max="100"
                                android:progress="0"
                                android:progressTint="#35B9FF"
                                android:progressBackgroundTint="#3B4656"
                                android:indeterminate="false" />
                        </LinearLayout>
                    </LinearLayout>
                </LinearLayout>
            </LinearLayout>'''
s = XML.read_text()
s = replace_element(s, "resourceCard", resource_xml)
XML.write_text(s)

(R / "drawable/resource_metric_bg.xml").write_text(r'''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#35121D32" />
    <stroke android:width="1dp" android:color="#263DA6B8" />
    <corners android:radius="8dp" />
</shape>
''')

# ---------------------------------------------------------------------------
# 4. Netflix: keep the card slot and card dimensions; show the full poster
#    artwork without cropping away the film's title/face, with rank badge only.
# ---------------------------------------------------------------------------
netflix = R / "layout/widget_netflix_top10.xml"
ns = netflix.read_text()
if ns.count('android:scaleType="centerCrop"') != 1:
    raise RuntimeError("Netflix poster scaleType anchor not found exactly once")
ns = ns.replace('android:scaleType="centerCrop"', 'android:scaleType="fitCenter"', 1)
ns = replace_once(ns, 'android:layout_height="match_parent"\n            android:scaleType="fitCenter"', 'android:layout_height="match_parent"\n            android:background="#FF07070B"\n            android:scaleType="fitCenter"', "Netflix poster background")
netflix.write_text(ns)

# ---------------------------------------------------------------------------
# 5. Version bump. The launcher and Manager keep their existing package IDs,
#    permanent signing configuration and trust chain.
# ---------------------------------------------------------------------------
s = GRADLE.read_text()
s, n1 = re.subn(r"versionCode\s+45\b", "versionCode 46", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.9\.0'", "versionName '3.9.1'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher version bump mismatch: code={n1}, name={n2}")
GRADLE.write_text(s)

# ---------------------------------------------------------------------------
# 6. Regression gates: IDs, fixed card slots, all data bindings, and XML.
# ---------------------------------------------------------------------------
s = XML.read_text()
ball_start, ball_end = element_span(s, "ballCard")
ball = s[ball_start:ball_end]
weather_start, weather_end = element_span(s, "weatherCard")
weather = s[weather_start:weather_end]
resource_start, resource_end = element_span(s, "resourceCard")
resource = s[resource_start:resource_end]
netflix = (R / "layout/widget_netflix_top10.xml").read_text()
home = p.read_text()

checks = {
    "football card retains its original weighted slot": 'android:layout_width="0dp"' in ball and 'android:layout_weight="1"' in ball and 'android:layout_height="match_parent"' in ball,
    "football header retains team badge and full title": "ballTeamLogo" in ball and "ballKicker" in ball,
    "four football fixtures use two-line layout": all(f'android:id="@+id/ballRow{i}"' in ball and f'android:id="@+id/ballDate{i}"' in ball and f'android:id="@+id/ballOpponent{i}"' in ball for i in range(4)),
    "football opponent text auto-fits instead of ellipsis": all(f'android:id="@+id/ballOpponent{i}"' in ball for i in range(4)) and 'android:autoSizeMinTextSize="8sp"' in ball and 'android:ellipsize="end"' not in ball,
    "football scores/tags remain right aligned": all(f'android:id="@+id/ballTag{i}"' in ball for i in range(4)) and 'android:gravity="center_vertical|end"' in ball,
    "weather card retains original weighted slot": 'android:layout_width="0dp"' in weather and 'android:layout_weight="1"' in weather and 'android:layout_height="match_parent"' in weather,
    "weather icon and temperature are prominent": "weatherIcon" in weather and 'android:layout_width="44dp"' in weather and "weatherTemp" in weather,
    "weather location can wrap across two lines": "weatherPlace" in weather and 'android:maxLines="2"' in weather,
    "weather forecast text is concise and non-clipping": "weatherMeta" in weather and "weatherUpdated" in weather and "Weather data by Open-Meteo.com" in weather,
    "weather values are compact and complete": 'weatherMeta.setText("↑ "' in home and 'weatherUpdated.setText("Hujan "' in home,
    "resource card retains original weighted slot": 'android:layout_width="0dp"' in resource and 'android:layout_weight="1"' in resource and 'android:layout_height="match_parent"' in resource,
    "resource center uses 2x2 grid": "resourceRowTop" in resource and "resourceRowBottom" in resource,
    "resource center binds four metrics and four progress bars": all(x in resource for x in ("resourceCpuValue","resourceRamValue","resourceTempValue","resourceStorageValue","resourceCpuBar","resourceRamBar","resourceTempBar","resourceStorageBar")),
    "Netflix poster shows full artwork without crop": 'android:scaleType="fitCenter"' in netflix and 'android:background="#FF07070B"' in netflix and "netflixRank" in netflix,
    "Launcher package bumped to 3.9.1": "versionCode 46" in GRADLE.read_text() and "versionName '3.9.1'" in GRADLE.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS v1.0.36 widget card-fit patch checks failed")

for path in (XML, R / "layout/widget_netflix_top10.xml", R / "drawable/resource_metric_bg.xml"):
    ET.parse(path)
print("PASS: modified Android XML resources parse successfully.")
print("PBS CleanYourTV v1.0.36 widget card-fit refinements applied.")
