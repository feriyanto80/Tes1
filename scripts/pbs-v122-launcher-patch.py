from pathlib import Path
import re

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
GRADLE = Path("launcher/app/build.gradle")

def edit(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

# Manager receiver: persist the selected weather endpoint mode.
p = J / "PbsManagerSettings.java"
edit(p,
'''        if(j.has("weather_api_key")){
            String key=j.optString("weather_api_key","").trim();
            if(!key.isEmpty()&&!key.matches("[A-Za-z0-9_-]{16,256}"))
                throw new IllegalArgumentException("Open-Meteo Commercial API key tidak valid.");
            e.putString(HomeWidgets.PREF_WEATHER_KEY,key);
        }''',
'''        if(j.has("weather_api_key")){
            String key=j.optString("weather_api_key","").trim();
            if(!key.isEmpty()&&!key.matches("[A-Za-z0-9_-]{16,256}"))
                throw new IllegalArgumentException("Open-Meteo Commercial API key tidak valid.");
            e.putString(HomeWidgets.PREF_WEATHER_KEY,key);
        }
        if(j.has("weather_mode")){
            String mode=j.optString("weather_mode","commercial");
            if(!"commercial".equals(mode)&&!"public".equals(mode))
                throw new IllegalArgumentException("Mode cuaca tidak dikenal.");
            e.putString(HomeWidgets.PREF_WEATHER_MODE,mode);
        }''',
"receive weather mode")

# Mark the intent so an already-visible Home activity rebuilds after Manager sync.
edit(p,
'''            Intent home = new Intent(context, MainActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);''',
'''            Intent home = new Intent(context, MainActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP)
                    .putExtra("pbs_manager_settings_applied", true);''',
"mark Manager settings intent")

main = J / "MainActivity.java"
edit(main,
'''        super.onNewIntent(intent);
        if (openLauncherSettingsIfAsked(intent)) return;''',
'''        super.onNewIntent(intent);
        if (intent != null && intent.getBooleanExtra("pbs_manager_settings_applied", false)) {
            recreate();
            return;
        }
        if (openLauncherSettingsIfAsked(intent)) return;''',
"recreate Home after Manager sync")

# Weather supports public no-key evaluation and commercial licensed production mode.
p = J / "HomeWidgets.java"
edit(p,
'''    private static final String PREF_WEATHER_LOCATION = "pbs_weather_location";
    static final String PREF_WEATHER_KEY = "pbs_open_meteo_commercial_key";''',
'''    private static final String PREF_WEATHER_LOCATION = "pbs_weather_location";
    static final String PREF_WEATHER_MODE = "pbs_weather_mode";
    static final String PREF_WEATHER_KEY = "pbs_open_meteo_commercial_key";''',
"weather mode preference")

edit(p,
'''        String apiKey = prefs.getString(PREF_WEATHER_KEY, "");
        if (apiKey == null || apiKey.trim().isEmpty()) {
            weatherPlace.setText(prefs.getString(PREF_NAME, DEFAULT_NAME));
            weatherCondition.setText("Atur Open-Meteo Commercial API Key di Manager");
            weatherUpdated.setText("Sumber data: Open-Meteo");
            return;
        }''',
'''        String apiKey = prefs.getString(PREF_WEATHER_KEY, "");
        String weatherMode = prefs.getString(PREF_WEATHER_MODE, "commercial");
        boolean publicMode = "public".equals(weatherMode);
        if (!publicMode && (apiKey == null || apiKey.trim().isEmpty())) {
            weatherPlace.setText(prefs.getString(PREF_NAME, DEFAULT_NAME));
            weatherCondition.setText("Open-Meteo Commercial API Key belum diisi");
            weatherUpdated.setText("Weather data by Open-Meteo.com");
            return;
        }''',
"allow public weather without commercial key")

edit(p,
'''        final String url = "https://customer-api.open-meteo.com/v1/forecast?latitude=" + lat + "&longitude=" + lon
                + "&current=temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m"
                + "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto&forecast_days=1"
                + "&apikey=" + android.net.Uri.encode(apiKey);''',
'''        String endpoint = publicMode ? "https://api.open-meteo.com/v1/forecast"
                : "https://customer-api.open-meteo.com/v1/forecast";
        String requestUrl = endpoint + "?latitude=" + lat + "&longitude=" + lon
                + "&current=temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m"
                + "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto&forecast_days=1";
        if (!publicMode) requestUrl += "&apikey=" + android.net.Uri.encode(apiKey);
        final String url = requestUrl;''',
"select Open-Meteo endpoint by mode")

edit(p,
'''            weatherUpdated.setText("Angin " + (Double.isNaN(wind) ? "--" : Math.round(wind)) + " km/j · Open-Meteo");''',
'''            weatherUpdated.setText("Angin " + (Double.isNaN(wind) ? "--" : Math.round(wind)) + " km/j · Weather data by Open-Meteo.com");''',
"show Open-Meteo attribution")

# Bump the launcher package version while preserving the permanent signing key.
s = GRADLE.read_text()
s, n1 = re.subn(r"versionCode\\s+31\\b", "versionCode 32", s, count=1)
s, n2 = re.subn(r"versionName\\s+'3\\.7\\.6'", "versionName '3.7.7'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.22 version bump mismatch: code={n1}, name={n2}")
GRADLE.write_text(s)

checks = {
    "Manager receiver accepts public/commercial weather mode": "PREF_WEATHER_MODE,mode" in (J / "PbsManagerSettings.java").read_text(),
    "Manager sync triggers Home recreation when already foreground": "pbs_manager_settings_applied" in (J / "PbsManagerSettings.java").read_text() and "pbs_manager_settings_applied" in main.read_text() and "recreate();" in main.read_text(),
    "Public Open-Meteo endpoint requires no API key": "https://api.open-meteo.com/v1/forecast" in p.read_text() and "if (!publicMode) requestUrl += \"&apikey=\"" in p.read_text(),
    "Commercial Open-Meteo endpoint remains available": "https://customer-api.open-meteo.com/v1/forecast" in p.read_text(),
    "Commercial key absence does not hide the weather card": "Open-Meteo Commercial API Key belum diisi" in p.read_text(),
    "Open-Meteo attribution present": "Weather data by Open-Meteo.com" in p.read_text(),
    "Launcher 3.7.7": "versionCode 32" in GRADLE.read_text() and "3.7.7" in GRADLE.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.22 Launcher patch checks failed")
