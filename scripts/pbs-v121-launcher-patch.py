from pathlib import Path
import re

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
XML = Path("launcher/app/src/main/res/layout/activity_main.xml")
GRADLE = Path("launcher/app/build.gradle")

def edit(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

# ---------------------------------------------------------------------------
# 1. Five-card Home dashboard: primary row (prayer/calendar/football) and
#    responsive secondary row (weather/resource). The second row collapses
#    completely when both optional cards are off.
# ---------------------------------------------------------------------------
p = XML
s = p.read_text()
edit(p,
'''        android:layout_height="140dp"
        android:layout_gravity="top|left"''',
'''        android:layout_height="wrap_content"
        android:layout_gravity="top|left"''',
"widget root wraps dynamic rows")
edit(p,
'''        android:orientation="horizontal"
        android:baselineAligned="false"''',
'''        android:orientation="vertical"
        android:baselineAligned="false"''',
"widget root vertical")
edit(p,
'''        <LinearLayout
            android:id="@+id/prayerCard"''',
'''        <LinearLayout
            android:id="@+id/widgetRowPrimary"
            android:layout_width="match_parent"
            android:layout_height="140dp"
            android:orientation="horizontal"
            android:baselineAligned="false">

        <LinearLayout
            android:id="@+id/prayerCard"''',
"wrap original three cards in primary row")
edit(p,
'''        </LinearLayout>
    </LinearLayout>

    <!-- Cinematic top shelf''',
'''        </LinearLayout>
        </LinearLayout>

        <LinearLayout
            android:id="@+id/widgetRowSecondary"
            android:layout_width="match_parent"
            android:layout_height="140dp"
            android:layout_marginTop="10dp"
            android:orientation="horizontal"
            android:baselineAligned="false"
            android:visibility="gone">

            <LinearLayout
                android:id="@+id/weatherCard"
                android:layout_width="0dp"
                android:layout_height="match_parent"
                android:layout_weight="1"
                android:background="@drawable/widget_card_bg"
                android:orientation="vertical"
                android:paddingStart="16dp"
                android:paddingEnd="16dp"
                android:paddingTop="10dp"
                android:paddingBottom="8dp">
                <TextView
                    android:id="@+id/weatherPlace"
                    style="@style/WidgetKicker"
                    android:text="CUACA HARI INI" />
                <TextView
                    android:id="@+id/weatherTemp"
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:singleLine="true"
                    android:text="--°"
                    android:textColor="#FFFFFFFF"
                    android:textSize="30sp"
                    android:fontFamily="@string/font_medium" />
                <TextView
                    android:id="@+id/weatherCondition"
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:singleLine="true"
                    android:ellipsize="end"
                    android:text="Memuat cuaca..."
                    android:textColor="#FFFFFFFF"
                    android:textSize="12sp"
                    android:fontFamily="@string/font_medium" />
                <TextView
                    android:id="@+id/weatherMeta"
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:singleLine="true"
                    android:ellipsize="end"
                    android:text="Min --° · Maks --° · RH --%"
                    android:textColor="#D9FFFFFF"
                    android:textSize="10sp"
                    android:fontFamily="@string/font_regular" />
                <TextView
                    android:id="@+id/weatherUpdated"
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:singleLine="true"
                    android:text="Open-Meteo"
                    android:textColor="#AFFFFFFF"
                    android:textSize="8sp"
                    android:fontFamily="@string/font_regular" />
            </LinearLayout>

            <LinearLayout
                android:id="@+id/resourceCard"
                android:layout_width="0dp"
                android:layout_height="match_parent"
                android:layout_weight="1"
                android:layout_marginStart="14dp"
                android:background="@drawable/widget_card_bg"
                android:orientation="vertical"
                android:paddingStart="16dp"
                android:paddingEnd="16dp"
                android:paddingTop="10dp"
                android:paddingBottom="8dp">
                <TextView
                    android:id="@+id/resourceTitle"
                    style="@style/WidgetKicker"
                    android:text="RESOURCE CENTER" />
                <TextView
                    android:id="@+id/resourceCpu"
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:singleLine="true"
                    android:text="CPU sistem: --%"
                    android:textColor="#FFFFFFFF"
                    android:textSize="13sp"
                    android:fontFamily="@string/font_medium" />
                <TextView
                    android:id="@+id/resourceRam"
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:singleLine="true"
                    android:text="RAM: -- / -- GB"
                    android:textColor="#FFFFFFFF"
                    android:textSize="13sp"
                    android:fontFamily="@string/font_medium" />
                <TextView
                    android:id="@+id/resourceThermal"
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:singleLine="true"
                    android:text="Thermal: --"
                    android:textColor="#D9FFFFFF"
                    android:textSize="12sp"
                    android:fontFamily="@string/font_medium" />
                <TextView
                    android:id="@+id/resourceProcess"
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:singleLine="true"
                    android:text="Launcher PSS: -- MB"
                    android:textColor="#AFFFFFFF"
                    android:textSize="9sp"
                    android:fontFamily="@string/font_regular" />
            </LinearLayout>
        </LinearLayout>
    </LinearLayout>

    <!-- Cinematic top shelf''',
"append weather and resource row")
# ---------------------------------------------------------------------------
# 2. HomeWidgets: visibility, responsive row layout, weather cache and
#    low-overhead resource sampler. Weather follows the saved prayer GPS/postal
#    coordinates. Thermal is a system status, not a fabricated CPU °C value.
# ---------------------------------------------------------------------------
p = J / "HomeWidgets.java"
s = p.read_text()
edit(p,
'''    private final View calCard, prayerCard, ballCard;''',
'''    private final View calCard, prayerCard, ballCard, weatherCard, resourceCard;
    private final android.widget.LinearLayout primaryRow, secondaryRow;
    private final TextView weatherPlace, weatherTemp, weatherCondition, weatherMeta, weatherUpdated;
    private final TextView resourceCpu, resourceRam, resourceThermal, resourceProcess;
    private boolean resourceScheduled, weatherFetching;
    private long lastCpuTotal = -1, lastCpuIdle = -1, lastProcessCpuMs = -1, lastProcessWallMs = -1;
    static final String PREF_SHOW_WEATHER = "widget_weather";
    static final String PREF_SHOW_RESOURCE_CENTER = "widget_resource_center";
    private static final String PREF_WEATHER_JSON = "pbs_weather_json";
    private static final String PREF_WEATHER_AT = "pbs_weather_at";
    private static final String PREF_WEATHER_LOCATION = "pbs_weather_location";
    static final String PREF_WEATHER_KEY = "pbs_open_meteo_commercial_key";
    private static final long WEATHER_REFRESH_MS = 30 * 60_000L;
    private final Runnable resourceTick = new Runnable() {
        @Override public void run() {
            if (activity.isFinishing() || resourceCard.getVisibility() != View.VISIBLE) {
                resourceScheduled = false;
                return;
            }
            updateResourceCenter();
            main.postDelayed(this, 10_000L);
        }
    };''',
"add widget fields and resource timer")
edit(p,
'''        boolean any = p.getBoolean(PREF_SHOW_PRAYER, true) || p.getBoolean(PREF_SHOW_CALENDAR, true)
                || p.getBoolean(PREF_SHOW_FOOTBALL, true);''',
'''        boolean any = p.getBoolean(PREF_SHOW_PRAYER, true) || p.getBoolean(PREF_SHOW_CALENDAR, true)
                || p.getBoolean(PREF_SHOW_FOOTBALL, true) || p.getBoolean(PREF_SHOW_WEATHER, false)
                || p.getBoolean(PREF_SHOW_RESOURCE_CENTER, false);''',
"all five widget visibility controls")
edit(p,
'''        this.density = res.getDisplayMetrics().density;
        prayerPlace = row.findViewById(R.id.prayerPlace);''',
'''        this.density = res.getDisplayMetrics().density;
        primaryRow = row.findViewById(R.id.widgetRowPrimary);
        secondaryRow = row.findViewById(R.id.widgetRowSecondary);
        prayerPlace = row.findViewById(R.id.prayerPlace);''',
"capture dashboard row containers")
edit(p,
'''        ballCard = row.findViewById(R.id.ballCard);
        shadowTexts(row, density);''',
'''        ballCard = row.findViewById(R.id.ballCard);
        weatherCard = row.findViewById(R.id.weatherCard);
        resourceCard = row.findViewById(R.id.resourceCard);
        weatherPlace = row.findViewById(R.id.weatherPlace);
        weatherTemp = row.findViewById(R.id.weatherTemp);
        weatherCondition = row.findViewById(R.id.weatherCondition);
        weatherMeta = row.findViewById(R.id.weatherMeta);
        weatherUpdated = row.findViewById(R.id.weatherUpdated);
        resourceCpu = row.findViewById(R.id.resourceCpu);
        resourceRam = row.findViewById(R.id.resourceRam);
        resourceThermal = row.findViewById(R.id.resourceThermal);
        resourceProcess = row.findViewById(R.id.resourceProcess);
        shadowTexts(row, density);''',
"bind weather and resource cards")
edit(p,
'''        boolean prayer = prefs.getBoolean(PREF_SHOW_PRAYER, true);
        boolean football = prefs.getBoolean(PREF_SHOW_FOOTBALL, true);
        applySkins(prayer, football);
        prayerCard.setVisibility(prayer ? View.VISIBLE : View.GONE);
        ballCard.setVisibility(football ? View.VISIBLE : View.GONE);''',
'''        boolean prayer = prefs.getBoolean(PREF_SHOW_PRAYER, true);
        boolean football = prefs.getBoolean(PREF_SHOW_FOOTBALL, true);
        boolean weather = prefs.getBoolean(PREF_SHOW_WEATHER, false);
        boolean resource = prefs.getBoolean(PREF_SHOW_RESOURCE_CENTER, false);
        applySkins(prayer, football);
        prayerCard.setVisibility(prayer ? View.VISIBLE : View.GONE);
        ballCard.setVisibility(football ? View.VISIBLE : View.GONE);
        weatherCard.setVisibility(weather ? View.VISIBLE : View.GONE);
        resourceCard.setVisibility(resource ? View.VISIBLE : View.GONE);''',
"update card visibility")
edit(p,
'''        if (football) {
            updateFootball(now.toInstant());
            maybeFetch(now.toInstant(), resumed);   // a hidden card fetches nothing
        }
        arrangeCards();''',
'''        if (football) {
            updateFootball(now.toInstant());
            maybeFetch(now.toInstant(), resumed);   // a hidden card fetches nothing
        }
        if (weather) maybeFetchWeather();
        if (resource) startResourceTick(); else stopResourceTick();
        arrangeCards();''',
"activate weather and resource updates")
# Replace arrangeCards with primary three-card layout plus responsive two-card secondary row.
s = p.read_text()
pattern = re.compile(r"    private void arrangeCards\(\) \{.*?\n    \}\n\n    private String lastStyleKey", re.S)
replacement = r'''    private void arrangeCards() {
        android.widget.LinearLayout r = primaryRow;
        String order = orderOf(prefs);
        View[] cards = new View[3];
        for (int i = 0; i < 3; i++) {
            char c = order.charAt(i);
            cards[i] = c == 'p' ? prayerCard : c == 'k' ? calCard : ballCard;
        }
        for (int i = 0; i < 3; i++) {
            if (r.getChildAt(i) != cards[i]) {
                r.removeView(cards[i]);
                r.addView(cards[i], i);
            }
        }
        boolean stretch = prefs.getBoolean(PREF_STRETCH, true);
        int align = Math.max(0, Math.min(2, prefs.getInt(PREF_ALIGN, 0)));
        int gap = (int) (14 * density);
        int rowWidth = r.getWidth() > 0 ? r.getWidth()
                : activity.getResources().getDisplayMetrics().widthPixels - (int) (132 * density);
        int third = Math.max(0, (rowWidth - 2 * gap) / 3);
        boolean first = true;
        boolean primaryVisible = false;
        for (View card : cards) {
            if (card.getVisibility() != View.VISIBLE) continue;
            primaryVisible = true;
            android.widget.LinearLayout.LayoutParams lp = (android.widget.LinearLayout.LayoutParams) card.getLayoutParams();
            int start = first ? 0 : gap;
            int width = stretch ? 0 : third;
            float weight = stretch ? 1f : 0f;
            if (lp.getMarginStart() != start || lp.width != width || lp.weight != weight) {
                lp.setMarginStart(start);
                lp.width = width;
                lp.weight = weight;
                card.setLayoutParams(lp);
            }
            first = false;
        }
        int gravity = stretch || align == 0 ? android.view.Gravity.START
                : align == 1 ? android.view.Gravity.CENTER_HORIZONTAL : android.view.Gravity.END;
        if (r.getGravity() != (gravity | android.view.Gravity.TOP)) r.setGravity(gravity | android.view.Gravity.TOP);
        r.setVisibility(primaryVisible ? View.VISIBLE : View.GONE);

        boolean showWeather = weatherCard.getVisibility() == View.VISIBLE;
        boolean showResource = resourceCard.getVisibility() == View.VISIBLE;
        secondaryRow.setVisibility(showWeather || showResource ? View.VISIBLE : View.GONE);
        if (showWeather && showResource) {
            setSecondaryCardParams(weatherCard, 0, stretch, rowWidth, gap);
            setSecondaryCardParams(resourceCard, gap, stretch, rowWidth, gap);
        } else if (showWeather) {
            setSecondaryCardParams(weatherCard, 0, true, rowWidth, gap);
        } else if (showResource) {
            setSecondaryCardParams(resourceCard, 0, true, rowWidth, gap);
        }
        row.setVisibility(primaryVisible || showWeather || showResource ? View.VISIBLE : View.GONE);
    }

    private void setSecondaryCardParams(View card, int margin, boolean stretch, int rowWidth, int gap) {
        android.widget.LinearLayout.LayoutParams lp = (android.widget.LinearLayout.LayoutParams) card.getLayoutParams();
        int width = stretch ? 0 : Math.max(0, (rowWidth - gap) / 2);
        float weight = stretch ? 1f : 0f;
        if (lp.getMarginStart() != margin || lp.width != width || lp.weight != weight) {
            lp.setMarginStart(margin);
            lp.width = width;
            lp.weight = weight;
            card.setLayoutParams(lp);
        }
    }

    private String lastStyleKey'''
s,n=pattern.subn(replacement,s,count=1)
if n!=1: raise RuntimeError("arrangeCards method anchor mismatch")
p.write_text(s)
edit(p,
'''        for (View card : new View[]{prayerCard, calCard, ballCard}) {''',
'''        for (View card : new View[]{prayerCard, calCard, ballCard, weatherCard, resourceCard}) {''',
"style all five widget cards")
edit(p,
'''    void shutdown() {
        io.shutdownNow();
        main.removeCallbacksAndMessages(null);
    }

    // ---- prayer''',
'''    void shutdown() {
        io.shutdownNow();
        main.removeCallbacksAndMessages(null);
        resourceScheduled = false;
    }

    // ---- weather and resource center --------------------------------------------------------------

    private void maybeFetchWeather() {
        double lat = Double.longBitsToDouble(prefs.getLong(PREF_LAT, Double.doubleToLongBits(DEFAULT_LAT)));
        double lon = Double.longBitsToDouble(prefs.getLong(PREF_LON, Double.doubleToLongBits(DEFAULT_LON)));
        if (!Double.isFinite(lat) || lat < -90 || lat > 90 || !Double.isFinite(lon) || lon < -180 || lon > 180) {
            weatherCondition.setText("Koordinat lokasi belum valid");
            return;
        }
        String locationKey = String.format(java.util.Locale.US, "%.5f,%.5f", lat, lon);
        String cachedLocation = prefs.getString(PREF_WEATHER_LOCATION, "");
        String cached = prefs.getString(PREF_WEATHER_JSON, "");
        String apiKey = prefs.getString(PREF_WEATHER_KEY, "");
        if (apiKey == null || apiKey.trim().isEmpty()) {
            weatherPlace.setText(prefs.getString(PREF_NAME, DEFAULT_NAME));
            weatherCondition.setText("Atur Open-Meteo Commercial API Key di Manager");
            weatherUpdated.setText("Sumber data: Open-Meteo");
            return;
        }
        if (!cached.isEmpty() && locationKey.equals(cachedLocation)) renderWeather(cached);
        long fetchedAt = prefs.getLong(PREF_WEATHER_AT, 0L);
        if (weatherFetching || (locationKey.equals(cachedLocation) &&
                System.currentTimeMillis() - fetchedAt < WEATHER_REFRESH_MS)) return;
        weatherFetching = true;
        final String key = locationKey;
        final String place = prefs.getString(PREF_NAME, DEFAULT_NAME);
        final String url = "https://customer-api.open-meteo.com/v1/forecast?latitude=" + lat + "&longitude=" + lon
                + "&current=temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m"
                + "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto&forecast_days=1"
                + "&apikey=" + android.net.Uri.encode(apiKey);
        io.execute(() -> {
            String body = null;
            String error = null;
            try {
                body = get(url);
                JSONObject check = new JSONObject(body);
                if (check.optJSONObject("current") == null) throw new Exception("Respons cuaca tidak lengkap");
                prefs.edit().putString(PREF_WEATHER_JSON, body).putString(PREF_WEATHER_LOCATION, key)
                        .putLong(PREF_WEATHER_AT, System.currentTimeMillis()).apply();
            } catch (Exception e) {
                error = e.getMessage() == null ? "Data cuaca tidak tersedia" : e.getMessage();
            }
            final String result = body;
            final String message = error;
            main.post(() -> {
                weatherFetching = false;
                if (weatherCard.getVisibility() != View.VISIBLE) return;
                if (result != null) renderWeather(result);
                else if (prefs.getString(PREF_WEATHER_JSON, "").isEmpty())
                    weatherCondition.setText("Cuaca: " + message);
                weatherPlace.setText(place);
            });
        });
    }

    private void renderWeather(String body) {
        try {
            JSONObject root = new JSONObject(body);
            JSONObject current = root.getJSONObject("current");
            JSONObject daily = root.getJSONObject("daily");
            double temp = current.optDouble("temperature_2m", Double.NaN);
            double humidity = current.optDouble("relative_humidity_2m", Double.NaN);
            double wind = current.optDouble("wind_speed_10m", Double.NaN);
            int code = current.optInt("weather_code", -1);
            JSONArray mins = daily.optJSONArray("temperature_2m_min");
            JSONArray maxs = daily.optJSONArray("temperature_2m_max");
            JSONArray rain = daily.optJSONArray("precipitation_probability_max");
            double min = mins == null || mins.length() == 0 ? Double.NaN : mins.optDouble(0, Double.NaN);
            double max = maxs == null || maxs.length() == 0 ? Double.NaN : maxs.optDouble(0, Double.NaN);
            int chance = rain == null || rain.length() == 0 ? -1 : rain.optInt(0, -1);
            String place = prefs.getString(PREF_NAME, DEFAULT_NAME);
            weatherPlace.setText(place == null || place.trim().isEmpty() ? "CUACA HARI INI" : place.toUpperCase(ID));
            weatherTemp.setText(Double.isNaN(temp) ? "--°" : Math.round(temp) + "°");
            weatherCondition.setText(weatherLabel(code));
            StringBuilder meta = new StringBuilder();
            meta.append("Min ").append(Double.isNaN(min) ? "--" : Math.round(min)).append("° · Maks ")
                    .append(Double.isNaN(max) ? "--" : Math.round(max)).append("°");
            if (!Double.isNaN(humidity)) meta.append(" · RH ").append(Math.round(humidity)).append("%");
            if (chance >= 0) meta.append(" · Hujan ").append(chance).append("%");
            weatherMeta.setText(meta.toString());
            weatherUpdated.setText("Angin " + (Double.isNaN(wind) ? "--" : Math.round(wind)) + " km/j · Open-Meteo");
        } catch (Exception e) {
            weatherCondition.setText("Format data cuaca tidak valid");
        }
    }

    private static String weatherLabel(int code) {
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
    }

    private void startResourceTick() {
        if (resourceScheduled) return;
        resourceScheduled = true;
        main.post(resourceTick);
    }

    private void stopResourceTick() {
        if (!resourceScheduled) return;
        main.removeCallbacks(resourceTick);
        resourceScheduled = false;
    }

    private void updateResourceCenter() {
        int cpu = readSystemCpuPercent();
        String cpuLabel = "CPU sistem";
        if (cpu < 0) {
            cpu = readProcessCpuPercent();
            cpuLabel = "CPU Launcher";
        }
        android.app.ActivityManager.MemoryInfo memory = new android.app.ActivityManager.MemoryInfo();
        android.app.ActivityManager am = (android.app.ActivityManager) activity.getSystemService(Context.ACTIVITY_SERVICE);
        if (am != null) am.getMemoryInfo(memory);
        long total = Math.max(0L, memory.totalMem);
        long available = Math.max(0L, memory.availMem);
        long used = Math.max(0L, total - available);
        android.os.Debug.MemoryInfo process = new android.os.Debug.MemoryInfo();
        android.os.Debug.getMemoryInfo(process);
        resourceCpu.setText(cpuLabel + ": " + (cpu < 0 ? "--" : cpu) + "%");
        resourceRam.setText("RAM: " + formatGb(used) + " / " + formatGb(total) + " GB");
        resourceProcess.setText("Launcher PSS: " + Math.max(0, process.getTotalPss() / 1024) + " MB");
        resourceThermal.setText("Thermal: " + thermalLabel());
    }

    private int readSystemCpuPercent() {
        try (java.io.BufferedReader reader = new java.io.BufferedReader(new java.io.FileReader("/proc/stat"))) {
            String line = reader.readLine();
            if (line == null || !line.startsWith("cpu ")) return -1;
            String[] fields = line.trim().split("\\s+");
            if (fields.length < 5) return -1;
            long total = 0L;
            for (int i = 1; i < fields.length; i++) total += Long.parseLong(fields[i]);
            long idle = Long.parseLong(fields[4]) + (fields.length > 5 ? Long.parseLong(fields[5]) : 0L);
            long dt = total - lastCpuTotal;
            long di = idle - lastCpuIdle;
            lastCpuTotal = total;
            lastCpuIdle = idle;
            if (dt <= 0L || di < 0L) return -1;
            return (int) Math.max(0, Math.min(100, Math.round(100.0 * (dt - di) / dt)));
        } catch (Exception ignored) {
            return -1;
        }
    }

    private int readProcessCpuPercent() {
        long wall = android.os.SystemClock.elapsedRealtime();
        long cpu = android.os.Process.getElapsedCpuTime();
        long dw = wall - lastProcessWallMs;
        long dc = cpu - lastProcessCpuMs;
        lastProcessWallMs = wall;
        lastProcessCpuMs = cpu;
        if (dw <= 0 || dc < 0) return -1;
        int cores = Math.max(1, Runtime.getRuntime().availableProcessors());
        return (int) Math.max(0, Math.min(100, Math.round(100.0 * dc / (dw * cores))));
    }

    private static String formatGb(long bytes) {
        return String.format(java.util.Locale.US, "%.1f", bytes / 1073741824.0);
    }

    private String thermalLabel() {
        if (android.os.Build.VERSION.SDK_INT < 29) return "tidak didukung Android";
        try {
            android.os.PowerManager pm = (android.os.PowerManager) activity.getSystemService(Context.POWER_SERVICE);
            if (pm == null) return "tidak tersedia";
            switch (pm.getCurrentThermalStatus()) {
                case android.os.PowerManager.THERMAL_STATUS_NONE: return "Normal";
                case android.os.PowerManager.THERMAL_STATUS_LIGHT: return "Light";
                case android.os.PowerManager.THERMAL_STATUS_MODERATE: return "Moderate";
                case android.os.PowerManager.THERMAL_STATUS_SEVERE: return "Severe";
                case android.os.PowerManager.THERMAL_STATUS_CRITICAL: return "Critical";
                case android.os.PowerManager.THERMAL_STATUS_EMERGENCY: return "Emergency";
                case android.os.PowerManager.THERMAL_STATUS_SHUTDOWN: return "Shutdown";
                default: return "Tidak diketahui";
            }
        } catch (Exception e) {
            return "tidak tersedia";
        }
    }

    // ---- prayer''',
"add weather and resource samplers")
# Do not let the new source exceed the existing single-worker request budget.
# All weather traffic shares the existing bounded I/O executor and a 30-minute cache.

# ---------------------------------------------------------------------------
# 3. FootballData.io provider. Use documented Bearer-auth endpoints and map
#    them to the existing Launcher fixture model. Automatic tries it first.
# ---------------------------------------------------------------------------
p = J / "PbsFootballProviders.java"
s = p.read_text()
edit(p,
'''    static final String API="api-football", AUTO="auto", SOFA="sofascore";
    static final String KEY="pbs_api_football_key", TEAM="pbs_api_football_team", WIDGET="pbs_sofa_widget";''',
'''    static final String API="api-football", AUTO="auto", SOFA="sofascore", FOOTBALLDATA="footballdata";
    static final String KEY="pbs_api_football_key", TEAM="pbs_api_football_team", WIDGET="pbs_sofa_widget";
    static final String FD_KEY="pbs_footballdata_key", FD_TEAM="pbs_footballdata_team";''',
"FootballData provider constants")
edit(p,
'''        return FootballSource.FOTMOB.equals(s)||FootballSource.GEMINI.equals(s)||API.equals(s)||AUTO.equals(s)||SOFA.equals(s);''',
'''        return FootballSource.FOTMOB.equals(s)||FootballSource.GEMINI.equals(s)||API.equals(s)||AUTO.equals(s)||SOFA.equals(s)||FOOTBALLDATA.equals(s);''',
"accept FootballData source")
edit(p,
'''    static boolean validKey(String key){return key.matches("[A-Za-z0-9_-]{16,128}");}''',
'''    static boolean validKey(String key){return key.matches("[A-Za-z0-9_-]{16,128}");}
    static boolean validFootballdataKey(String key){return key.matches("[A-Za-z0-9_-]{16,256}");}''',
"validate FootballData API key")
edit(p,
'''        if(SOFA.equals(source))return "Sofascore";
        return FootballSource.GEMINI.equals(source)?"Gemini":"FotMob";''',
'''        if(SOFA.equals(source))return "Sofascore";
        if(FOOTBALLDATA.equals(source))return "FootballData.io";
        return FootballSource.GEMINI.equals(source)?"Gemini":"FotMob";''',
"provider display label")
edit(p,
'''        if(API.equals(source))return validKey(p.getString(KEY,""))&&p.getString(TEAM,"").matches("[0-9]{1,10}");
        if(FootballSource.GEMINI.equals(source))''',
'''        if(API.equals(source))return validKey(p.getString(KEY,""))&&p.getString(TEAM,"").matches("[0-9]{1,10}");
        if(FOOTBALLDATA.equals(source))return validFootballdataKey(p.getString(FD_KEY,""))&&p.getString(FD_TEAM,"").matches("[0-9]{1,12}");
        if(FootballSource.GEMINI.equals(source))''',
"provider configuration guard")
# Insert Bearer-authenticated Footballdata.io request helper and fixture normalizer before logo().
anchor = '''    private static String logo(JSONObject team){'''
fd_methods = r'''    private static JSONObject getFootballdata(Context c,String path)throws Exception{
        SharedPreferences p=FootballSource.prefs(c);
        String key=p.getString(FD_KEY,"");
        if(!validFootballdataKey(key))throw new Exception("FootballData.io: masukkan API key di Manager.");
        long now=System.currentTimeMillis();
        long last=p.getLong("pbs_fd_last_request",0L);
        if(now-last<1500L)throw new Exception("FootballData.io: jeda permintaan aktif.");
        p.edit().putLong("pbs_fd_last_request",now).apply();
        HttpURLConnection conn=(HttpURLConnection)new URL("https://footballdata.io/api/v1/"+path).openConnection();
        conn.setConnectTimeout(10000);conn.setReadTimeout(15000);
        conn.setRequestProperty("Authorization","Bearer "+key);
        conn.setRequestProperty("Accept","application/json");
        try{
            int code=conn.getResponseCode();
            if(code==401||code==403)throw new Exception("FootballData.io: HTTP "+code+" key ditolak.");
            if(code==429)throw new Exception("FootballData.io: kuota bulanan habis (HTTP 429).");
            if(code!=200)throw new Exception("FootballData.io: HTTP "+code);
            try(InputStream in=conn.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
                byte[] b=new byte[8192];int n;
                while((n=in.read(b))!=-1){
                    if(out.size()+n>3*1024*1024)throw new Exception("FootballData.io: respons terlalu besar.");
                    out.write(b,0,n);
                }
                JSONObject json=new JSONObject(out.toString("UTF-8"));
                if(!json.optBoolean("success",false)){
                    JSONObject err=json.optJSONObject("error");
                    throw new Exception("FootballData.io: "+(err==null?"API menolak permintaan.":err.optString("message","API menolak permintaan.")));
                }
                JSONObject meta=json.optJSONObject("meta");
                if(meta!=null){
                    int used=meta.optInt("requests_used",-1),limit=meta.optInt("requests_limit",-1);
                    if(used>=0)p.edit().putInt("pbs_fd_used",used).apply();
                    if(limit>=0)p.edit().putInt("pbs_fd_limit",limit).apply();
                }
                return json;
            }
        }finally{conn.disconnect();}
    }

    static String footballdataFixtures(Context c,String nativeTeamId)throws Exception{
        SharedPreferences p=FootballSource.prefs(c);
        String teamId=p.getString(FD_TEAM,"");
        if(!teamId.matches("[0-9]{1,12}"))throw new Exception("FootballData.io: pilih tim dari Manager.");
        java.time.LocalDate today=java.time.LocalDate.now(java.time.ZoneId.of("Asia/Jakarta"));
        String path="matches?team_id="+teamId+"&from="+today.minusDays(1)+"&to="+today.plusDays(90)+"&limit=40";
        JSONObject json=getFootballdata(c,path);
        Object data=json.opt("data");
        JSONArray list=data instanceof JSONArray?(JSONArray)data:null;
        if(list==null&&data instanceof JSONObject){
            JSONObject d=(JSONObject)data;
            list=d.optJSONArray("matches");
            if(list==null)list=d.optJSONArray("fixtures");
            if(list==null){
                JSONObject results=d.optJSONObject("results");
                if(results!=null)list=results.optJSONArray("matches");
            }
        }
        if(list==null)throw new Exception("FootballData.io: format daftar pertandingan tidak dikenali.");
        ArrayList<JSONObject> events=new ArrayList<>();
        HashSet<String> seen=new HashSet<>();
        for(int i=0;i<list.length();i++){
            JSONObject m=list.optJSONObject(i);if(m==null)continue;
            String id=m.optString("match_id",m.optString("id",""));
            if(!id.matches("[0-9]{1,16}")||!seen.add(id))continue;
            JSONObject home=m.optJSONObject("home_team"),away=m.optJSONObject("away_team");
            if(home==null||away==null)continue;
            String homeId=home.optString("team_id",home.optString("id",""));
            String awayId=away.optString("team_id",away.optString("id",""));
            if(!teamId.equals(homeId)&&!teamId.equals(awayId))continue;
            String rawStatus=m.optString("status","scheduled").toLowerCase(java.util.Locale.ROOT);
            if(rawStatus.contains("cancel")||rawStatus.contains("postpon")||rawStatus.equals("abandoned"))continue;
            boolean finished=rawStatus.matches(".*(complete|finished|full.?time|ft|aet|pen).*");
            boolean live=!finished&&(rawStatus.matches(".*(live|in.?progress|1h|2h|half.?time|ht|extra.?time).*"));
            long sec=m.optLong("date_unix",0L);
            boolean noTime=false;
            if(sec<=0L){
                String dateTime=m.optString("match_datetime",m.optString("kickoff_at",m.optString("date_time","")));
                try{
                    sec=Instant.parse(dateTime).getEpochSecond();
                }catch(Exception ignored){
                    String date=m.optString("match_date",dateTime);
                    try{sec=java.time.LocalDate.parse(date.substring(0,10)).atTime(12,0).atZone(java.time.ZoneId.of("Asia/Jakarta")).toEpochSecond();noTime=true;}
                    catch(Exception bad){continue;}
                }
            }
            Instant start=Instant.ofEpochSecond(sec);
            if(start.isBefore(Instant.now().minusSeconds(36*3600L))||start.isAfter(Instant.now().plusSeconds(100*86400L)))continue;
            JSONObject score=m.optJSONObject("score");
            String hs=score==null?"":score.isNull("home")?"":score.optString("home","");
            String as=score==null?"":score.isNull("away")?"":score.optString("away","");
            String minute=m.optString("minute","");
            if("HT".equalsIgnoreCase(minute)||rawStatus.contains("half_time"))minute="HT";
            JSONObject league=m.optJSONObject("league");
            String homeName=home.optString("team_name",home.optString("name","Home"));
            String awayName=away.optString("team_name",away.optString("name","Away"));
            JSONObject e=new JSONObject().put("idEvent","fd-"+id).put("strTimestamp",start.toString())
                .put("noTime",noTime).put("idHomeTeam",teamId.equals(homeId)?nativeTeamId:"fd-"+homeId)
                .put("idAwayTeam",teamId.equals(awayId)?nativeTeamId:"fd-"+awayId)
                .put("strHomeTeam",homeName).put("strAwayTeam",awayName)
                .put("strHomeTeamBadge",safeLogo(home.optString("team_logo",home.optString("logo",""))))
                .put("strAwayTeamBadge",safeLogo(away.optString("team_logo",away.optString("logo",""))))
                .put("strLeague",league==null?"":league.optString("name",""))
                .put("fmStatus",true).put("fmStarted",live||finished).put("fmFinished",finished)
                .put("liveText",live?(minute.isEmpty()?"LIVE":minute.matches("[0-9]{1,3}")?minute+"'":minute):"");
            if((live||finished)&&!hs.isEmpty()&&!as.isEmpty())e.put("intHomeScore",hs).put("intAwayScore",as);
            events.add(e);
        }
        events.sort(Comparator.comparing(e->e.optString("strTimestamp")));
        JSONArray out=new JSONArray();for(JSONObject e:events)out.put(e);
        return new JSONObject().put("events",out).put("pbs_provider",FOOTBALLDATA).toString();
    }

    private static String safeLogo(String value){
        return value!=null&&value.startsWith("https://")&&value.length()<2048?value:"";
    }

'''
edit(p,anchor,fd_methods+anchor,"insert FootballData fixture client")
# FootballSource provider routing: FootballData first in Automatic, explicit selection supported.
p = J / "FootballSource.java"
edit(p,
'''        String[] order=PbsFootballProviders.AUTO.equals(source)?
            new String[]{PbsFootballProviders.API,GEMINI,FOTMOB}:new String[]{source};''',
'''        String[] order=PbsFootballProviders.AUTO.equals(source)?
            new String[]{PbsFootballProviders.FOOTBALLDATA,PbsFootballProviders.API,GEMINI,FOTMOB}:new String[]{source};''',
"Automatic prioritizes FootballData")
edit(p,
'''                String body=PbsFootballProviders.API.equals(provider)?PbsFootballProviders.fixtures(c,teamId):
                    GEMINI.equals(provider)?gemini(c,teamId,teamName):fotmob(teamId);''',
'''                String body=PbsFootballProviders.FOOTBALLDATA.equals(provider)?PbsFootballProviders.footballdataFixtures(c,teamId):
                    PbsFootballProviders.API.equals(provider)?PbsFootballProviders.fixtures(c,teamId):
                    GEMINI.equals(provider)?gemini(c,teamId,teamName):fotmob(teamId);''',
"dispatch FootballData fixtures")
# Manager settings receiver must persist every Home widget switch and FootballData credential.
p = J / "PbsManagerSettings.java"
edit(p,
'''        if (j.has("show_football")) e.putBoolean(HomeWidgets.PREF_SHOW_FOOTBALL, j.getBoolean("show_football"));
        if (j.has("show_prayer")) e.putBoolean(HomeWidgets.PREF_SHOW_PRAYER, j.getBoolean("show_prayer"));''',
'''        if (j.has("show_football")) e.putBoolean(HomeWidgets.PREF_SHOW_FOOTBALL, j.getBoolean("show_football"));
        if (j.has("show_prayer")) e.putBoolean(HomeWidgets.PREF_SHOW_PRAYER, j.getBoolean("show_prayer"));
        if (j.has("show_calendar")) e.putBoolean(HomeWidgets.PREF_SHOW_CALENDAR, j.getBoolean("show_calendar"));
        if (j.has("show_weather")) e.putBoolean(HomeWidgets.PREF_SHOW_WEATHER, j.getBoolean("show_weather"));
        if (j.has("show_resource_center")) e.putBoolean(HomeWidgets.PREF_SHOW_RESOURCE_CENTER, j.getBoolean("show_resource_center"));''',
"receive all five Home widget switches")
edit(p,
'''        if (j.has("football_source")) {''',
'''        if(j.has("footballdata_key")){
            String key=j.optString("footballdata_key","").trim();
            if(!key.isEmpty()&&!PbsFootballProviders.validFootballdataKey(key))
                throw new IllegalArgumentException("FootballData.io key tidak valid.");
            e.putString(PbsFootballProviders.FD_KEY,key);footballChanged=true;
        }
        if(j.has("footballdata_team")){
            String id=j.optString("footballdata_team","");
            if(!id.isEmpty()&&!id.matches("[0-9]{1,12}"))
                throw new IllegalArgumentException("ID tim FootballData.io tidak valid.");
            e.putString(PbsFootballProviders.FD_TEAM,id);footballChanged=true;
        }
        if(j.has("weather_api_key")){
            String key=j.optString("weather_api_key","").trim();
            if(!key.isEmpty()&&!key.matches("[A-Za-z0-9_-]{16,256}"))
                throw new IllegalArgumentException("Open-Meteo Commercial API key tidak valid.");
            e.putString(HomeWidgets.PREF_WEATHER_KEY,key);
        }
        if (j.has("football_source")) {''',
"receive FootballData key and team")
# Cache identity must include FootballData team ID.
p = J / "HomeWidgets.java"
edit(p,
'''        if(PbsFootballProviders.API.equals(source)||PbsFootballProviders.AUTO.equals(source))
            return source+":"+FootballSource.teamId(activity)+":"+prefs.getString(PbsFootballProviders.TEAM,"")+":"+FootballSource.teamName(activity);''',
'''        if(PbsFootballProviders.API.equals(source)||PbsFootballProviders.AUTO.equals(source)||PbsFootballProviders.FOOTBALLDATA.equals(source))
            return source+":"+FootballSource.teamId(activity)+":"+prefs.getString(PbsFootballProviders.TEAM,"")+":"
                +prefs.getString(PbsFootballProviders.FD_TEAM,"")+":"+FootballSource.teamName(activity);''',
"FootballData team cache key")
# A conservative schedule avoids exhausting the small monthly quota on a TV left on all day.
edit(p,
'''        boolean fotmob = FootballSource.FOTMOB.equals(source);
        boolean multi = PbsFootballProviders.API.equals(source)||PbsFootballProviders.AUTO.equals(source);''',
'''        boolean footballdata = PbsFootballProviders.FOOTBALLDATA.equals(source) || PbsFootballProviders.AUTO.equals(source);
        boolean fotmob = FootballSource.FOTMOB.equals(source);
        boolean multi = PbsFootballProviders.API.equals(source)||PbsFootballProviders.AUTO.equals(source);''',
"recognize low-quota FootballData source")
edit(p,
'''        if (fotmob && !cached.isEmpty()) {''',
'''        if ((fotmob || footballdata || multi) && !cached.isEmpty()) {''',
"recognize status-aware FootballData cache")
edit(p,
'''        if (fotmob) {''',
'''        if (fotmob || footballdata || multi) {''',
"recognize live FootballData status")
edit(p,
'''        } else if (!fotmob) {''',
'''        } else if (!fotmob && !footballdata) {''',
"separate FootballData due calculation")
edit(p,
'''        if(multi)retry=Math.max(retry,15*60_000L);''',
'''        if(multi && !footballdata)retry=Math.max(retry,15*60_000L);''',
"keep auto provider polling budget")
edit(p,
'''        if(multi && fetchedAt!=0)due=t-fetchedAt>=60*60_000L;''',
'''        if(multi && !footballdata && fetchedAt!=0)due=t-fetchedAt>=60*60_000L;''',
"keep API-Football polling budget")
edit(p,
'''        long retry = inPlay ? 60_000L : RETRY_MS;''',
'''        long retry = footballdata ? (inPlay ? 10 * 60_000L : 30 * 60_000L) : (inPlay ? 60_000L : RETRY_MS);''',
"FootballData bounded retry")
edit(p,
'''        } else {
            long every = FOTMOB_EVERY_MS;''',
'''        } else if (footballdata) {
            long every = inPlay ? 10 * 60_000L : 60 * 60_000L;
            due = t - fetchedAt >= every;
        } else {
            long every = FOTMOB_EVERY_MS;''',
"FootballData 10m live and 60m normal cache")
# The original v1.0.18 video engine remains untouched. Launcher build version 3.7.6.
s = GRADLE.read_text()
s,n1 = re.subn(r"versionCode\s+30\b","versionCode 31",s,count=1)
s,n2 = re.subn(r"versionName\s+'3\.7\.5'","versionName '3.7.6'",s,count=1)
if n1!=1 or n2!=1: raise RuntimeError(f"Launcher version bump mismatch: code={n1}, name={n2}")
GRADLE.write_text(s)

# Static safety checks for all required feature anchors.
checks = {
    "five widgets and dynamic secondary row": all(x in XML.read_text() for x in ("widgetRowPrimary","widgetRowSecondary","weatherCard","resourceCard")),
    "calendar/prayer/football plus weather/resource visibility": all(x in (J/"HomeWidgets.java").read_text() for x in ("PREF_SHOW_WEATHER","PREF_SHOW_RESOURCE_CENTER","maybeFetchWeather","updateResourceCenter")),
    "weather cache and Open-Meteo commercial endpoint": "Open-Meteo" in XML.read_text() and "customer-api.open-meteo.com" in (J/"HomeWidgets.java").read_text() and "PREF_WEATHER_KEY" in (J/"HomeWidgets.java").read_text(),
    "FootballData Bearer auth and documented matches endpoint": "Authorization" in (J/"PbsFootballProviders.java").read_text() and "matches?team_id=" in (J/"PbsFootballProviders.java").read_text(),
    "Manager receiver syncs widget toggles, FootballData and commercial weather credentials": all(x in (J/"PbsManagerSettings.java").read_text() for x in ("show_calendar","show_weather","show_resource_center","footballdata_key","footballdata_team","weather_api_key")),
    "Automatic FootballData fallback": "new String[]{PbsFootballProviders.FOOTBALLDATA,PbsFootballProviders.API,GEMINI,FOTMOB}" in (J/"FootballSource.java").read_text(),
    "Launcher 3.7.6": "versionCode 31" in GRADLE.read_text() and "3.7.6" in GRADLE.read_text(),
}
for name,ok in checks.items():
    print(("PASS" if ok else "FAIL")+": "+name)
if not all(checks.values()): raise SystemExit("PBS v1.0.21 launcher patch checks failed")
