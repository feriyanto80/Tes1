from pathlib import Path
import re

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
R = Path("launcher/app/src/main/res")
GRADLE = Path("launcher/app/build.gradle")

def edit(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

# 1) Header weather summary sits beside the clock; the existing date remains below it.
p = R / "layout/activity_main.xml"
edit(p,
'''                        <!-- Shamsi date ("27 Mehr 1405"), shown when shamsi_date is on. -->''',
'''                        <TextView
                            android:id="@+id/pbsHeaderWeather"
                            android:gravity="left"
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:singleLine="true"
                            android:ellipsize="end"
                            android:textColor="#F2FFFFFF"
                            android:textSize="17sp"
                            android:fontFamily="@string/font_medium"
                            android:includeFontPadding="false" />

                        <!-- Shamsi date ("27 Mehr 1405"), shown when shamsi_date is on. -->''',
"add clock-side weather summary")

# 2) Dedicated full-width Netflix Top 10 row. It is appended after the existing five
# cards by HomeWidgets, so the existing widget order and per-row setting stay intact.
netflix_xml = r'''<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/netflixCard"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="horizontal"
    android:gravity="center_vertical"
    android:background="@drawable/widget_card_bg"
    android:padding="10dp"
    android:clipChildren="false"
    android:clipToPadding="false">

    <ImageView
        android:id="@+id/netflixPoster"
        android:layout_width="112dp"
        android:layout_height="match_parent"
        android:layout_marginEnd="12dp"
        android:scaleType="centerCrop"
        android:src="@drawable/badge_placeholder"
        android:contentDescription="Poster film Netflix Top 10" />

    <View
        android:layout_width="1dp"
        android:layout_height="match_parent"
        android:layout_marginEnd="14dp"
        android:background="#337F9AA9" />

    <LinearLayout
        android:id="@+id/netflixContent"
        android:layout_width="0dp"
        android:layout_height="match_parent"
        android:layout_weight="1"
        android:gravity="center_vertical"
        android:orientation="vertical"
        android:alpha="1">

        <TextView
            android:id="@+id/netflixHeader"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:singleLine="true"
            android:text="NETFLIX TOP 10  •  INDONESIA"
            android:textColor="#FFFF526B"
            android:textSize="12sp"
            android:fontFamily="@string/font_medium"
            android:letterSpacing="0.08" />

        <LinearLayout
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginTop="5dp"
            android:gravity="center_vertical"
            android:orientation="horizontal">

            <TextView
                android:id="@+id/netflixRank"
                android:layout_width="42dp"
                android:layout_height="30dp"
                android:gravity="center"
                android:background="#FFE92D49"
                android:text="#1"
                android:textColor="#FFFFFFFF"
                android:textSize="17sp"
                android:fontFamily="@string/font_medium" />

            <TextView
                android:id="@+id/netflixTitle"
                android:layout_width="0dp"
                android:layout_height="wrap_content"
                android:layout_weight="1"
                android:layout_marginStart="10dp"
                android:maxLines="1"
                android:ellipsize="end"
                android:textColor="#FFFFFFFF"
                android:textSize="20sp"
                android:fontFamily="@string/font_medium" />
        </LinearLayout>

        <TextView
            android:id="@+id/netflixBrief"
            android:layout_width="match_parent"
            android:layout_height="0dp"
            android:layout_weight="1"
            android:layout_marginTop="5dp"
            android:gravity="top"
            android:maxLines="2"
            android:ellipsize="end"
            android:textColor="#E6FFFFFF"
            android:textSize="13sp"
            android:fontFamily="@string/font_regular" />

        <TextView
            android:id="@+id/netflixPager"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:gravity="right"
            android:singleLine="true"
            android:text="BERGANTI OTOMATIS  •  1/10"
            android:textColor="#99FFFFFF"
            android:textSize="9sp"
            android:fontFamily="@string/font_medium"
            android:letterSpacing="0.05" />
    </LinearLayout>
</LinearLayout>
'''
(R / "layout/widget_netflix_top10.xml").write_text(netflix_xml)

# 3) HomeWidgets: calendar mode, header weather, Netflix data/cache/rotation and
# a dedicated full-width row after the existing responsive five-card dashboard.
p = J / "HomeWidgets.java"
s = p.read_text()
s = s.replace("import java.util.concurrent.Executors;\n",
              "import java.util.concurrent.Executors;\nimport java.util.HashSet;\nimport java.util.Set;\nimport java.util.regex.Matcher;\nimport java.util.regex.Pattern;\n", 1)
p.write_text(s)

edit(p,
'''    private final View calCard, prayerCard, ballCard, weatherCard, resourceCard;''',
'''    private final View calCard, prayerCard, ballCard, weatherCard, resourceCard, netflixCard;
    private final View calDetail, netflixContent;
    private final TextView headerWeather, netflixRank, netflixTitle, netflixBrief, netflixPager;
    private final android.widget.ImageView netflixPoster;''',
"bind Netflix and header views")

edit(p,
'''    private boolean resourceScheduled, weatherFetching;''',
'''    private boolean resourceScheduled, weatherFetching;
    private boolean netflixFetching, netflixRotationStarted;
    private final java.util.List<NetflixEntry> netflixEntries = new java.util.ArrayList<>();
    private int netflixIndex;
    private final Set<String> netflixBriefPending = java.util.Collections.synchronizedSet(new HashSet<>());
    private final Runnable netflixRotation = new Runnable() {
        @Override public void run() {
            if (activity.isFinishing() || netflixCard.getVisibility() != View.VISIBLE) {
                netflixRotationStarted = false;
                return;
            }
            if (netflixEntries.size() > 1) showNetflixEntry((netflixIndex + 1) % netflixEntries.size());
            main.postDelayed(this, 15_000L);
        }
    };''',
"add bounded Netflix rotation state")

edit(p,
'''    static final String PREF_SHOW_RESOURCE_CENTER = "widget_resource_center";''',
'''    static final String PREF_SHOW_RESOURCE_CENTER = "widget_resource_center";
    static final String PREF_SHOW_NETFLIX = "widget_netflix_top10";
    static final String PREF_CALENDAR_MODE = "widget_calendar_mode";
    private static final String PREF_NETFLIX_CACHE = "pbs_netflix_top10_cache";
    private static final String PREF_NETFLIX_AT = "pbs_netflix_top10_at";
    private static final long NETFLIX_REFRESH_MS = 6 * 60 * 60_000L;
    private static final int NETFLIX_HEIGHT_DP = 156;''',
"add Netflix and calendar preferences")

edit(p,
'''        this.density = res.getDisplayMetrics().density;
        primaryRow = row.findViewById(R.id.widgetRowPrimary);''',
'''        this.density = res.getDisplayMetrics().density;
        headerWeather = activity.findViewById(R.id.pbsHeaderWeather);
        if (headerWeather != null)
            headerWeather.setText(prefs.getString(PREF_NAME, DEFAULT_NAME) + "  •  Cuaca memuat...");
        primaryRow = row.findViewById(R.id.widgetRowPrimary);''',
"bind header weather summary")

edit(p,
'''        calMonth = row.findViewById(R.id.calMonth);
        ballKicker = row.findViewById(R.id.ballKicker);''',
'''        calMonth = row.findViewById(R.id.calMonth);
        calDetail = (View) calWeekday.getParent();
        ballKicker = row.findViewById(R.id.ballKicker);''',
"bind calendar detail panel")

edit(p,
'''        resourceCard = row.findViewById(R.id.resourceCard);
        weatherPlace = row.findViewById(R.id.weatherPlace);''',
'''        resourceCard = row.findViewById(R.id.resourceCard);
        netflixCard = android.view.LayoutInflater.from(activity).inflate(R.layout.widget_netflix_top10, row, false);
        netflixContent = netflixCard.findViewById(R.id.netflixContent);
        netflixPoster = netflixCard.findViewById(R.id.netflixPoster);
        netflixRank = netflixCard.findViewById(R.id.netflixRank);
        netflixTitle = netflixCard.findViewById(R.id.netflixTitle);
        netflixBrief = netflixCard.findViewById(R.id.netflixBrief);
        netflixPager = netflixCard.findViewById(R.id.netflixPager);
        weatherPlace = row.findViewById(R.id.weatherPlace);''',
"inflate Netflix card and bind content")

edit(p,
'''                || p.getBoolean(PREF_SHOW_RESOURCE_CENTER, false);''',
'''                || p.getBoolean(PREF_SHOW_RESOURCE_CENTER, false)
                || p.getBoolean(PREF_SHOW_NETFLIX, true);''',
"include Netflix in Home widget activation")

edit(p,
'''        boolean resource = prefs.getBoolean(PREF_SHOW_RESOURCE_CENTER, false);
        applySkins(prayer, football);''',
'''        boolean resource = prefs.getBoolean(PREF_SHOW_RESOURCE_CENTER, false);
        boolean netflix = prefs.getBoolean(PREF_SHOW_NETFLIX, true);
        applySkins(prayer, football);''',
"read Netflix visibility preference")

edit(p,
'''        resourceCard.setVisibility(resource ? View.VISIBLE : View.GONE);''',
'''        resourceCard.setVisibility(resource ? View.VISIBLE : View.GONE);
        netflixCard.setVisibility(netflix ? View.VISIBLE : View.GONE);''',
"apply Netflix card visibility")

edit(p,
'''        if (weather) maybeFetchWeather();
        if (resource) startResourceTick(); else stopResourceTick();
        arrangeCards();''',
'''        // The header weather summary remains active even when the separate Weather card is hidden.
        if (weather || headerWeather != null) maybeFetchWeather();
        if (resource) startResourceTick(); else stopResourceTick();
        if (netflix) {
            maybeFetchNetflix();
            startNetflixRotation();
        } else {
            stopNetflixRotation();
        }
        arrangeCards();''',
"refresh header weather and Netflix independently")

# Replace the existing five-card arrangement with five responsive cards plus a
# full-width Netflix feature row. Existing Widgets-in-a-Row remains capped at 5.
s = p.read_text()
pattern = re.compile(r"    private String lastStyleKey = \"\";\n    private String lastArrangementKey = \"\";\n\n    private void arrangeCards\(\) \{.*?\n    \}", re.S)
replacement = r'''    private String lastStyleKey = "";
    private String lastArrangementKey = "";

    /**
     * The original five cards keep their selected per-row layout. Netflix is a
     * separate full-width feature row so it never becomes a cramped sixth tile.
     */
    private void arrangeCards() {
        android.widget.LinearLayout container = (android.widget.LinearLayout) row;
        String order = orderOf(prefs);
        View[] allCards = new View[5];
        for (int i = 0; i < 3; i++) {
            char c = order.charAt(i);
            allCards[i] = c == 'p' ? prayerCard : c == 'k' ? calCard : ballCard;
        }
        allCards[3] = weatherCard;
        allCards[4] = resourceCard;

        java.util.ArrayList<View> visible = new java.util.ArrayList<>();
        StringBuilder mask = new StringBuilder();
        for (View card : allCards) {
            boolean show = card != null && card.getVisibility() == View.VISIBLE;
            mask.append(show ? '1' : '0');
            if (show) visible.add(card);
        }

        boolean showNetflix = netflixCard != null && netflixCard.getVisibility() == View.VISIBLE;
        int perRow = Math.max(1, Math.min(5, prefs.getInt(PREF_WIDGETS_PER_ROW, 3)));
        boolean stretch = prefs.getBoolean(PREF_STRETCH, true);
        int align = Math.max(0, Math.min(2, prefs.getInt(PREF_ALIGN, 0)));
        int gap = Math.round(14 * density);
        int rowGap = Math.round(10 * density);
        int rowWidth = container.getWidth() > 0 ? container.getWidth()
                : activity.getResources().getDisplayMetrics().widthPixels - Math.round(132 * density);
        int baseRowCount = (visible.size() + perRow - 1) / perRow;
        int rowCount = baseRowCount + (showNetflix ? 1 : 0);

        String layoutKey = order + "|" + mask + "|" + showNetflix + "|" + perRow + "|" + stretch + "|" + align + "|" + rowWidth;
        if (layoutKey.equals(lastArrangementKey) && container.getChildCount() == rowCount) return;

        container.removeAllViews();
        for (View card : allCards) {
            if (card != null && card.getParent() instanceof android.view.ViewGroup) {
                ((android.view.ViewGroup) card.getParent()).removeView(card);
            }
        }
        if (netflixCard.getParent() instanceof android.view.ViewGroup) {
            ((android.view.ViewGroup) netflixCard.getParent()).removeView(netflixCard);
        }

        if (visible.isEmpty() && !showNetflix) {
            container.setVisibility(View.GONE);
            android.view.ViewGroup.LayoutParams emptyParams = container.getLayoutParams();
            if (emptyParams != null && emptyParams.height != 0) {
                emptyParams.height = 0;
                container.setLayoutParams(emptyParams);
            }
            lastArrangementKey = layoutKey;
            container.requestLayout();
            return;
        }

        container.setVisibility(View.VISIBLE);
        container.setClipChildren(false);
        container.setClipToPadding(false);

        int cardHeight = Math.round(140 * density);
        int netflixHeight = Math.round(NETFLIX_HEIGHT_DP * density);
        int baseHeight = baseRowCount * cardHeight + Math.max(0, baseRowCount - 1) * rowGap;
        int targetHeight = baseHeight + (showNetflix ? netflixHeight + (baseRowCount > 0 ? rowGap : 0) : 0);
        android.view.ViewGroup.LayoutParams rootParams = container.getLayoutParams();
        if (rootParams != null && rootParams.height != targetHeight) {
            rootParams.height = targetHeight;
            container.setLayoutParams(rootParams);
        }

        int gravity = stretch || align == 0 ? android.view.Gravity.START
                : align == 1 ? android.view.Gravity.CENTER_HORIZONTAL : android.view.Gravity.END;
        int fixedWidth = Math.max(1, (rowWidth - (perRow - 1) * gap) / perRow);

        for (int start = 0; start < visible.size(); start += perRow) {
            int end = Math.min(visible.size(), start + perRow);
            android.widget.LinearLayout line = new android.widget.LinearLayout(activity);
            line.setOrientation(android.widget.LinearLayout.HORIZONTAL);
            line.setBaselineAligned(false);
            line.setGravity(gravity | android.view.Gravity.TOP);
            line.setClipChildren(false);
            line.setClipToPadding(false);

            android.widget.LinearLayout.LayoutParams lineParams =
                    new android.widget.LinearLayout.LayoutParams(
                            android.view.ViewGroup.LayoutParams.MATCH_PARENT, cardHeight);
            if (start > 0) lineParams.topMargin = rowGap;
            container.addView(line, lineParams);

            for (int i = start; i < end; i++) {
                View card = visible.get(i);
                android.widget.LinearLayout.LayoutParams cardParams = stretch
                        ? new android.widget.LinearLayout.LayoutParams(0,
                                android.view.ViewGroup.LayoutParams.MATCH_PARENT, 1f)
                        : new android.widget.LinearLayout.LayoutParams(fixedWidth,
                                android.view.ViewGroup.LayoutParams.MATCH_PARENT);
                if (i > start) cardParams.setMarginStart(gap);
                line.addView(card, cardParams);
            }
        }

        if (showNetflix) {
            android.widget.LinearLayout featureRow = new android.widget.LinearLayout(activity);
            featureRow.setOrientation(android.widget.LinearLayout.HORIZONTAL);
            featureRow.setClipChildren(false);
            featureRow.setClipToPadding(false);
            android.widget.LinearLayout.LayoutParams featureParams =
                    new android.widget.LinearLayout.LayoutParams(
                            android.view.ViewGroup.LayoutParams.MATCH_PARENT, netflixHeight);
            if (baseRowCount > 0) featureParams.topMargin = rowGap;
            container.addView(featureRow, featureParams);
            featureRow.addView(netflixCard, new android.widget.LinearLayout.LayoutParams(
                    android.view.ViewGroup.LayoutParams.MATCH_PARENT,
                    android.view.ViewGroup.LayoutParams.MATCH_PARENT));
        }

        lastArrangementKey = layoutKey;
        container.requestLayout();
        android.util.Log.i("PBS_WIDGETS", "Home widgets: visible=" + visible.size()
                + ", netflix=" + showNetflix + ", perRow=" + perRow + ", rows=" + rowCount
                + ", heightPx=" + targetHeight);
    }'''
s, n = pattern.subn(replacement, s, count=1)
if n != 1:
    raise RuntimeError("Netflix-aware responsive card arrangement anchor mismatch")
p.write_text(s)

# Add Netflix to the existing card styling pass.
edit(p,
'''new View[]{prayerCard, calCard, ballCard, weatherCard, resourceCard}''',
'''new View[]{prayerCard, calCard, ballCard, weatherCard, resourceCard, netflixCard}''',
"style Netflix with existing PBS glass cards")

# Calendar Detail preserves the current left day/Hijri panel. Simple hides only
# that detail panel; MonthView expands and displays month + year.
edit(p,
'''    static final String PREF_SHOW_CALENDAR = "widget_calendar";''',
'''    static final String PREF_SHOW_CALENDAR = "widget_calendar";

    static String calendarModeOf(SharedPreferences p) {
        return "simple".equals(p.getString(PREF_CALENDAR_MODE, "detail")) ? "simple" : "detail";
    }''',
"add shared calendar mode helper")

edit(p,
'''        calMonth.setDate(today);
        calHijri.setText(hijriText(now, true));''',
'''        calMonth.setDate(today);
        boolean simple = "simple".equals(prefs.getString(PREF_CALENDAR_MODE, "detail"));
        calDetail.setVisibility(simple ? View.GONE : View.VISIBLE);
        calHijri.setText(simple ? "" : hijriText(now, true));''',
"switch calendar Simple and Detail modes")

# Weather summary is always updated from the same Open-Meteo response as the
# existing Weather card. It uses the saved prayer location as its city label.
edit(p,
'''            weatherCondition.setText("Koordinat lokasi belum valid");
            return;''',
'''            weatherCondition.setText("Koordinat lokasi belum valid");
            updateHeaderWeather(prefs.getString(PREF_NAME, DEFAULT_NAME), "--°", "Lokasi belum valid", -1);
            return;''',
"show location fallback in clock header")

edit(p,
'''            weatherUpdated.setText("Weather data by Open-Meteo.com");
            return;''',
'''            weatherUpdated.setText("Weather data by Open-Meteo.com");
            updateHeaderWeather(prefs.getString(PREF_NAME, DEFAULT_NAME), "--°", "Cuaca belum diatur", -1);
            return;''',
"show weather setup state in clock header")

edit(p,
'''                weatherFetching = false;
                if (weatherCard.getVisibility() != View.VISIBLE) return;
                if (result != null) renderWeather(result);
                else if (prefs.getString(PREF_WEATHER_JSON, "").isEmpty())
                    weatherCondition.setText("Cuaca: " + message);
                weatherPlace.setText(place);''',
'''                weatherFetching = false;
                if (result != null) renderWeather(result);
                else if (weatherCard.getVisibility() == View.VISIBLE
                        && prefs.getString(PREF_WEATHER_JSON, "").isEmpty())
                    weatherCondition.setText("Cuaca: " + message);
                if (weatherCard.getVisibility() == View.VISIBLE) weatherPlace.setText(place);
                if (result == null && headerWeather != null
                        && prefs.getString(PREF_WEATHER_JSON, "").isEmpty())
                    updateHeaderWeather(place, "--°", "Cuaca tidak tersedia", -1);''',
"update clock header when Weather card is hidden")

edit(p,
'''            weatherCondition.setText(weatherLabel(code));
            StringBuilder meta = new StringBuilder();''',
'''            weatherCondition.setText(weatherLabel(code));
            updateHeaderWeather(place, Double.isNaN(temp) ? "--°" : Math.round(temp) + "°",
                    weatherLabel(code), code);
            StringBuilder meta = new StringBuilder();''',
"render current weather beside clock")

edit(p,
'''            case 2: return "Berawan sebagian";''',
'''            case 2: return "Cerah berawan";''',
"use concise Indonesian weather label")

# Change month title from month-only to the exact month + year requested.
p = J / "MonthView.java"
edit(p,
'''        c.drawText(MONTHS[date.getMonthValue() - 1], 0, title.getTextSize(), title);''',
'''        c.drawText(MONTHS[date.getMonthValue() - 1] + " " + date.getYear(), 0, title.getTextSize(), title);''',
"show month and year in calendar grid")

# Add compact header formatting and Netflix Top 10 feed/cache/rotation.
p = J / "HomeWidgets.java"
anchor = '''    private static String weatherLabel(int code) {
        switch (code) {
            case 0: return "Cerah";
            case 1: return "Cerah sebagian";
            case 2: return "Berawan sebagian";
            case 3: return "Mendung";
            case 45: case 48: return "Kabut";
            case 51: case 53: case 55: return "Gerimis";
            case 56: case 57: return "Gerimis membeku";
            case 61: case 63: case 65: return "Hujan";
            case 66: case 67: return "Hujan membeku";
            case 71: case 73: case 75: return "Salju";
            case 80: case 81: case 82: return "Hujan lokal";
            case 85: case 86: return "Hujan salju";
            case 95: case 96: case 99: return "Badai petir";
            default: return "Kondisi cuaca";
        }
    }'''
netflix_methods = r'''    private void updateHeaderWeather(String place, String temperature, String condition, int code) {
        if (headerWeather == null) return;
        String city = place == null || place.trim().isEmpty() ? DEFAULT_NAME : place.trim();
        String glyph = code == 0 ? "☀" : (code == 1 || code == 2 || code == 3 ? "☁"
                : (code >= 51 ? "☂" : "☁"));
        headerWeather.setText(city + "  •  " + glyph + " " + temperature + " " + condition);
    }

    private static final class NetflixEntry {
        int rank;
        String title;
        String posterUrl;
        String titleId;
        String brief;
        NetflixEntry(int rank, String title, String posterUrl, String titleId, String brief) {
            this.rank = rank;
            this.title = title;
            this.posterUrl = posterUrl;
            this.titleId = titleId;
            this.brief = brief;
        }
    }

    private void maybeFetchNetflix() {
        if (netflixEntries.isEmpty()) netflixEntries.addAll(loadNetflixCache());
        if (!netflixEntries.isEmpty()) showNetflixEntry(Math.min(netflixIndex, netflixEntries.size() - 1));
        long fetchedAt = prefs.getLong(PREF_NETFLIX_AT, 0L);
        if (netflixFetching || System.currentTimeMillis() - fetchedAt < NETFLIX_REFRESH_MS) return;
        netflixFetching = true;
        io.execute(() -> {
            java.util.List<NetflixEntry> fresh = fetchNetflixTop10();
            main.post(() -> {
                netflixFetching = false;
                if (!fresh.isEmpty()) {
                    netflixEntries.clear();
                    netflixEntries.addAll(fresh);
                    netflixIndex = 0;
                    prefs.edit().putLong(PREF_NETFLIX_AT, System.currentTimeMillis()).apply();
                    saveNetflixCache();
                    showNetflixEntry(0);
                } else {
                    prefs.edit().putLong(PREF_NETFLIX_AT, System.currentTimeMillis()).apply();
                    if (netflixEntries.isEmpty()) {
                        netflixTitle.setText("Top 10 belum tersedia");
                        netflixBrief.setText("Data Netflix Indonesia belum dapat dimuat. Periksa koneksi internet TV.");
                        netflixPager.setText("SUMBER: NETFLIX TUDUM");
                    }
                }
            });
        });
    }

    private void startNetflixRotation() {
        if (netflixRotationStarted || netflixCard.getVisibility() != View.VISIBLE) return;
        netflixRotationStarted = true;
        main.postDelayed(netflixRotation, 15_000L);
    }

    private void stopNetflixRotation() {
        main.removeCallbacks(netflixRotation);
        netflixRotationStarted = false;
    }

    private void showNetflixEntry(int index) {
        if (netflixEntries.isEmpty()) return;
        netflixIndex = Math.max(0, Math.min(index, netflixEntries.size() - 1));
        NetflixEntry entry = netflixEntries.get(netflixIndex);
        Runnable bind = () -> {
            netflixRank.setText("#" + entry.rank);
            netflixTitle.setText(entry.title);
            netflixBrief.setText(entry.brief == null || entry.brief.isEmpty()
                    ? "Masuk daftar Netflix Top 10 Movies Indonesia." : entry.brief);
            netflixPager.setText("BERGANTI OTOMATIS  •  " + (netflixIndex + 1) + "/" + netflixEntries.size());
            Badges.show(netflixPoster, entry.posterUrl, io, main, true);
            fetchNetflixBriefIfNeeded(entry);
        };
        netflixContent.animate().cancel();
        netflixContent.animate().alpha(0f).setDuration(170).withEndAction(() -> {
            bind.run();
            netflixContent.animate().alpha(1f).setDuration(220).start();
        }).start();
    }

    private void fetchNetflixBriefIfNeeded(NetflixEntry entry) {
        if (entry.brief != null && !entry.brief.isEmpty()) return;
        final String key = entry.titleId == null || entry.titleId.isEmpty() ? entry.title : entry.titleId;
        if (!netflixBriefPending.add(key)) return;
        io.execute(() -> {
            String brief = fetchNetflixBrief(entry);
            if (brief == null || brief.trim().isEmpty())
                brief = "Masuk peringkat #" + entry.rank + " Netflix Top 10 Movies Indonesia.";
            entry.brief = brief;
            saveNetflixCache();
            final String result = brief;
            main.post(() -> {
                netflixBriefPending.remove(key);
                if (!netflixEntries.isEmpty() && netflixEntries.get(netflixIndex) == entry)
                    netflixBrief.setText(result);
                if (entry.posterUrl != null && !entry.posterUrl.isEmpty())
                    Badges.show(netflixPoster, entry.posterUrl, io, main, true);
            });
        });
    }

    private java.util.List<NetflixEntry> loadNetflixCache() {
        java.util.ArrayList<NetflixEntry> out = new java.util.ArrayList<>();
        try {
            JSONArray array = new JSONArray(prefs.getString(PREF_NETFLIX_CACHE, "[]"));
            for (int i = 0; i < array.length() && i < 10; i++) {
                JSONObject o = array.optJSONObject(i);
                if (o == null) continue;
                String title = o.optString("title", "").trim();
                if (title.isEmpty()) continue;
                out.add(new NetflixEntry(o.optInt("rank", i + 1), title,
                        o.optString("poster", ""), o.optString("id", ""), o.optString("brief", "")));
            }
        } catch (Exception e) {
            android.util.Log.w("PBS_NETFLIX", "Ignoring invalid Top 10 cache", e);
        }
        return out;
    }

    private void saveNetflixCache() {
        try {
            JSONArray array = new JSONArray();
            for (NetflixEntry e : netflixEntries) {
                JSONObject o = new JSONObject();
                o.put("rank", e.rank);
                o.put("title", e.title);
                o.put("poster", e.posterUrl == null ? "" : e.posterUrl);
                o.put("id", e.titleId == null ? "" : e.titleId);
                o.put("brief", e.brief == null ? "" : e.brief);
                array.put(o);
            }
            prefs.edit().putString(PREF_NETFLIX_CACHE, array.toString()).apply();
        } catch (Exception e) {
            android.util.Log.w("PBS_NETFLIX", "Could not persist Top 10 cache", e);
        }
    }

    private static java.util.List<NetflixEntry> fetchNetflixTop10() {
        try {
            String html = getNetflix("https://www.netflix.com/tudum/top10/indonesia", 5 * 1024 * 1024);
            java.util.List<NetflixEntry> parsed = parseNetflixHtml(html);
            if (!parsed.isEmpty()) return parsed;
            return parseNetflixWeeklyJson(html);
        } catch (Exception e) {
            android.util.Log.w("PBS_NETFLIX", "Official Netflix Top 10 fetch failed", e);
            return java.util.Collections.emptyList();
        }
    }

    private static java.util.List<NetflixEntry> parseNetflixHtml(String html) {
        java.util.ArrayList<NetflixEntry> out = new java.util.ArrayList<>();
        java.util.HashSet<String> seen = new java.util.HashSet<>();
        String lower = html.toLowerCase(Locale.ROOT);
        int start = lower.indexOf("top 10 movies in indonesia");
        String section = start >= 0 ? html.substring(start) : html;
        Matcher images = Pattern.compile("(?is)<img\\b[^>]*>").matcher(section);
        while (images.find() && out.size() < 10) {
            String tag = images.group();
            String alt = htmlAttribute(tag, "alt");
            String src = htmlAttribute(tag, "src");
            if (src.isEmpty()) src = htmlAttribute(tag, "data-src");
            if (src.isEmpty()) {
                String srcset = htmlAttribute(tag, "srcset");
                if (srcset.isEmpty()) srcset = htmlAttribute(tag, "data-srcset");
                if (!srcset.isEmpty()) src = srcset.split(",")[0].trim().split("\\s+")[0];
            }
            if (src.startsWith("//")) src = "https:" + src;
            if (!src.toLowerCase(Locale.ROOT).contains("nflximg.net")) continue;
            String title = cleanNetflixText(alt).replaceFirst("(?i)^image:\\s*", "").trim();
            if (title.isEmpty()) continue;
            String key = title.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "");
            if (key.isEmpty() || !seen.add(key)) continue;
            int left = Math.max(0, images.start() - 900);
            int right = Math.min(section.length(), images.end() + 500);
            Matcher id = Pattern.compile("(?i)/title/(\\d{5,})").matcher(section.substring(left, right));
            String titleId = "";
            while (id.find()) titleId = id.group(1);
            out.add(new NetflixEntry(out.size() + 1, title, src, titleId, ""));
        }
        return out;
    }

    private static java.util.List<NetflixEntry> parseNetflixWeeklyJson(String html) {
        java.util.ArrayList<NetflixEntry> out = new java.util.ArrayList<>();
        try {
            int key = html.indexOf("weeklyTopTen");
            if (key < 0) return out;
            int begin = html.indexOf('[', key);
            int end = matchingJsonArrayEnd(html, begin);
            if (begin < 0 || end <= begin) return out;
            JSONArray rows = new JSONArray(html.substring(begin, end + 1));
            java.util.HashSet<String> seen = new java.util.HashSet<>();
            for (int i = 0; i < rows.length() && out.size() < 10; i++) {
                JSONObject o = rows.optJSONObject(i);
                if (o == null) continue;
                String category = o.optString("category", "films").toLowerCase(Locale.ROOT);
                if (!category.contains("film")) continue;
                String title = o.optString("name", o.optString("showName", "")).trim();
                if (title.isEmpty() || !seen.add(title.toLowerCase(Locale.ROOT))) continue;
                String id = o.optString("showId", o.optString("id", ""));
                out.add(new NetflixEntry(o.optInt("rank", out.size() + 1), title, "", id, ""));
            }
        } catch (Exception e) {
            android.util.Log.w("PBS_NETFLIX", "Could not parse Netflix Top 10 JSON", e);
        }
        return out;
    }

    private static int matchingJsonArrayEnd(String value, int begin) {
        if (begin < 0) return -1;
        int depth = 0;
        boolean quoted = false, escaped = false;
        for (int i = begin; i < value.length(); i++) {
            char c = value.charAt(i);
            if (quoted) {
                if (escaped) escaped = false;
                else if (c == '\\') escaped = true;
                else if (c == '"') quoted = false;
            } else if (c == '"') quoted = true;
            else if (c == '[') depth++;
            else if (c == ']' && --depth == 0) return i;
        }
        return -1;
    }

    private static String htmlAttribute(String tag, String name) {
        Matcher m = Pattern.compile("(?is)\\b" + Pattern.quote(name) + "\\s*=\\s*([\\\"'])(.*?)\\1").matcher(tag);
        return m.find() ? cleanNetflixText(m.group(2)) : "";
    }

    private static String cleanNetflixText(String value) {
        if (value == null) return "";
        return value.replace("&amp;", "&").replace("&quot;", "\\\"")
                .replace("&#39;", "'").replace("&#x27;", "'")
                .replace("&lt;", "<").replace("&gt;", ">")
                .replace("&#8217;", "'").replace("&#8211;", "-").trim();
    }

    private static String metaContent(String html, String key) {
        Matcher tags = Pattern.compile("(?is)<meta\\b[^>]*>").matcher(html);
        while (tags.find()) {
            String tag = tags.group();
            String property = htmlAttribute(tag, "property");
            String name = htmlAttribute(tag, "name");
            if (key.equalsIgnoreCase(property) || key.equalsIgnoreCase(name)) {
                String content = htmlAttribute(tag, "content");
                if (!content.isEmpty()) return content;
            }
        }
        return "";
    }

    private static String getNetflix(String url, int maxBytes) throws Exception {
        java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(url).openConnection();
        c.setConnectTimeout(12_000);
        c.setReadTimeout(18_000);
        c.setInstanceFollowRedirects(true);
        c.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 12; Android TV) AppleWebKit/537.36 Chrome/120.0 Safari/537.36");
        c.setRequestProperty("Accept-Language", "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7");
        try {
            int status = c.getResponseCode();
            if (status != 200) throw new java.io.IOException("HTTP " + status);
            try (InputStream in = c.getInputStream();
                 ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[8192];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    out.write(buffer, 0, n);
                    if (out.size() > maxBytes) throw new java.io.IOException("Netflix response too large");
                }
                return new String(out.toByteArray(), StandardCharsets.UTF_8);
            }
        } finally {
            c.disconnect();
        }
    }

    private static String fetchNetflixBrief(NetflixEntry entry) {
        if (entry.titleId != null && !entry.titleId.isEmpty()) {
            try {
                String html = getNetflix("https://www.netflix.com/title/" + entry.titleId, 2 * 1024 * 1024);
                String brief = metaContent(html, "og:description");
                if (brief.isEmpty()) brief = metaContent(html, "description");
                String poster = metaContent(html, "og:image");
                if ((entry.posterUrl == null || entry.posterUrl.isEmpty()) && poster.contains("nflx"))
                    entry.posterUrl = poster;
                if (!brief.isEmpty()) return brief.length() > 220 ? brief.substring(0, 217) + "..." : brief;
            } catch (Exception e) {
                android.util.Log.w("PBS_NETFLIX", "Netflix title detail unavailable for " + entry.title, e);
            }
        }
        String encodedTitle = android.net.Uri.encode(entry.title);
        for (String language : new String[]{"id", "en"}) {
            try {
                String url = "https://" + language + ".wikipedia.org/api/rest_v1/page/summary/" + encodedTitle;
                JSONObject page = new JSONObject(getNetflix(url, 1024 * 1024));
                String extract = page.optString("extract", "").trim();
                if (!extract.isEmpty()) return extract.length() > 220 ? extract.substring(0, 217) + "..." : extract;
            } catch (Exception ignored) {
            }
        }
        return "Masuk peringkat #" + entry.rank + " Netflix Top 10 Movies Indonesia.";
    }

'''
edit(p, anchor, anchor + "\n\n" + netflix_methods, "add Netflix feed and header formatting")

# Stop Netflix rotation with the existing worker lifecycle.
edit(p,
'''        io.shutdownNow();
        main.removeCallbacksAndMessages(null);
        resourceScheduled = false;''',
'''        io.shutdownNow();
        main.removeCallbacksAndMessages(null);
        resourceScheduled = false;
        netflixRotationStarted = false;''',
"stop Netflix rotation on Home shutdown")

# 4) Allow official Netflix poster hosts through the existing bounded artwork cache.
p = J / "Badges.java"
edit(p,
'''        if (url == null || url.isEmpty() || !url.startsWith("https://")
                || !(url.startsWith("https://images.fotmob.com/") || url.contains("thesportsdb.com/")
                || url.startsWith("https://a.espncdn.com/"))) {''',
'''        boolean netflixArtwork = url != null && (url.startsWith("https://dnm.nflximg.net/")
                || url.startsWith("https://occ.a.nflxso.net/"));
        if (url == null || url.isEmpty() || !url.startsWith("https://")
                || !(netflixArtwork || url.startsWith("https://images.fotmob.com/") || url.contains("thesportsdb.com/")
                || url.startsWith("https://a.espncdn.com/"))) {''',
"allow official Netflix poster image hosts")
edit(p,
'''        if (url.startsWith("https://a.espncdn.com/i/")) {''',
'''        if (url.startsWith("https://dnm.nflximg.net/") || url.startsWith("https://occ.a.nflxso.net/")) return url;
        if (url.startsWith("https://a.espncdn.com/i/")) {''',
"keep Netflix poster URL unmodified")
edit(p,
'''            opts.inSampleSize = Math.max(1, Math.min(size.outWidth, size.outHeight) / 96);''',
'''            int target = url.contains("nflximg.net") || url.contains("nflxso.net") ? 320 : 96;
            opts.inSampleSize = Math.max(1, Math.min(size.outWidth, size.outHeight) / target);''',
"decode Netflix artwork at poster resolution")

# 5) Launcher Settings: Netflix visibility and calendar display mode.
p = R / "layout/activity_launcher_settings.xml"
edit(p,
'''        <TextView
            android:id="@+id/calendarChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />''',
'''        <TextView
            android:id="@+id/calendarChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />
        <TextView
            android:id="@+id/calendarModeChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />
        <TextView
            android:id="@+id/showNetflixChoice"
            style="@style/SettingsRow"
            android:layout_marginTop="10dp" />''',
"add Launcher calendar mode and Netflix controls")

p = J / "LauncherSettingsActivity.java"
edit(p,
'''        cardSwitch(R.id.calendarChoice, HomeWidgets.PREF_SHOW_CALENDAR, "Kartu kalender");
        cardSwitch(R.id.showFootballChoice, HomeWidgets.PREF_SHOW_FOOTBALL, "Kartu bola");''',
'''        cardSwitch(R.id.calendarChoice, HomeWidgets.PREF_SHOW_CALENDAR, "Kartu kalender");
        TextView calendarMode = findViewById(R.id.calendarModeChoice);
        Runnable calendarModeLabel = () -> calendarMode.setText("Tampilan kalender: "
                + ("simple".equals(HomeWidgets.calendarModeOf(choices)) ? "Simple" : "Detail"));
        calendarModeLabel.run();
        calendarMode.setOnClickListener(v -> {
            String next = "simple".equals(HomeWidgets.calendarModeOf(choices)) ? "detail" : "simple";
            choices.edit().putString(HomeWidgets.PREF_CALENDAR_MODE, next).apply();
            changed();
            calendarModeLabel.run();
        });
        cardSwitch(R.id.showNetflixChoice, HomeWidgets.PREF_SHOW_NETFLIX, "Netflix Top 10 Indonesia");
        cardSwitch(R.id.showFootballChoice, HomeWidgets.PREF_SHOW_FOOTBALL, "Kartu bola");''',
"wire Launcher calendar mode and Netflix toggle")

# 6) TV Manager receiver: accept, validate and read back the same controls.
p = J / "PbsManagerSettings.java"
edit(p,
'''        if (j.has("show_calendar")) e.putBoolean(HomeWidgets.PREF_SHOW_CALENDAR, j.getBoolean("show_calendar"));
        if (j.has("show_weather")) e.putBoolean(HomeWidgets.PREF_SHOW_WEATHER, j.getBoolean("show_weather"));''',
'''        if (j.has("show_calendar")) e.putBoolean(HomeWidgets.PREF_SHOW_CALENDAR, j.getBoolean("show_calendar"));
        if (j.has("show_netflix")) e.putBoolean(HomeWidgets.PREF_SHOW_NETFLIX, j.getBoolean("show_netflix"));
        if (j.has("calendar_display_mode")) {
            String calendarMode = j.optString("calendar_display_mode", "detail").trim();
            if (!"simple".equals(calendarMode) && !"detail".equals(calendarMode))
                throw new IllegalArgumentException("Mode kalender tidak valid.");
            e.putString(HomeWidgets.PREF_CALENDAR_MODE, calendarMode);
        }
        if (j.has("show_weather")) e.putBoolean(HomeWidgets.PREF_SHOW_WEATHER, j.getBoolean("show_weather"));''',
"receive Netflix and calendar settings")
edit(p,
'''                + "\\\\nshow_calendar=" + p.getBoolean(HomeWidgets.PREF_SHOW_CALENDAR, true)
                + "\\\\nshow_football="''',
'''                + "\\\\nshow_calendar=" + p.getBoolean(HomeWidgets.PREF_SHOW_CALENDAR, true)
                + "\\\\nshow_netflix=" + p.getBoolean(HomeWidgets.PREF_SHOW_NETFLIX, true)
                + "\\\\ncalendar_display_mode=" + HomeWidgets.calendarModeOf(p)
                + "\\\\nshow_football="''',
"write Netflix and calendar state read-back")

# 7) Give Netflix its own subtle red accent while retaining PBS Cinematic glass.
p = J / "WidgetStyle.java"
edit(p,
'''            int rim = card.getId() == R.id.prayerCard ? 0xAA36D4C8 : 0x668FA7B5;''',
'''            int rim = card.getId() == R.id.prayerCard ? 0xAA36D4C8
                    : card.getId() == R.id.netflixCard ? 0xAAFF526B : 0x668FA7B5;''',
"add Netflix red cinematic rim")

# 8) Launcher package version and regression gates.
s = GRADLE.read_text()
s, n1 = re.subn(r"versionCode\\s+42\\b", "versionCode 43", s, count=1)
s, n2 = re.subn(r"versionName\\s+'3\\.8\\.7'", "versionName '3.8.8'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.33 version bump mismatch: code={n1}, name={n2}")
GRADLE.write_text(s)

home = (J / "HomeWidgets.java").read_text()
manager = (J / "PbsManagerSettings.java").read_text()
main_xml = (R / "layout/activity_main.xml").read_text()
launcher_settings = (J / "LauncherSettingsActivity.java").read_text()
checks = {
    "clock header has weather summary beside time": "pbsHeaderWeather" in main_xml and "updateHeaderWeather(" in home,
    "header weather continues when Weather card is off": "if (weather || headerWeather != null) maybeFetchWeather();" in home,
    "calendar Simple and Detail modes are distinct": all(x in home for x in ('PREF_CALENDAR_MODE', 'calDetail.setVisibility(simple ? View.GONE : View.VISIBLE)', 'calendarModeOf')),
    "calendar month grid shows month and year": 'MONTHS[date.getMonthValue() - 1] + " " + date.getYear()' in (J / "MonthView.java").read_text(),
    "Netflix widget is an independent full-width row": "featureRow.addView(netflixCard" in home and "NETFLIX_HEIGHT_DP" in home,
    "Netflix widget can be switched off": "PREF_SHOW_NETFLIX" in home and "showNetflixChoice" in launcher_settings,
    "Netflix Top 10 fetches official Indonesia Tudum page": "https://www.netflix.com/tudum/top10/indonesia" in home,
    "Netflix poster hosts are allowlisted": "dnm.nflximg.net" in (J / "Badges.java").read_text(),
    "Manager receiver validates calendar mode and Netflix toggle": all(x in manager for x in ("show_netflix", "calendar_display_mode", "Mode kalender tidak valid")),
    "Launcher 3.8.8": "versionCode 43" in GRADLE.read_text() and "3.8.8" in GRADLE.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.33 launcher patch checks failed")
print("PBS CleanYourTV v1.0.33 Smart Header, Netflix Top 10 and Dual Calendar patch applied.")
