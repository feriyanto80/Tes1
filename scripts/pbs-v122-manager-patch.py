from pathlib import Path

F = Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
A = Path("app/src/main/kotlin/tv/cleanyour/app")

def edit(p, old, new, label, count=1):
    s = p.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    p.write_text(s.replace(old, new, count))

# Persist a deliberate choice between public non-commercial evaluation and
# licensed commercial production. Commercial remains the default.
p = F / "PbsTvSettings.kt"
edit(p,
'''    val weatherApiKey: String = "",
    val sofaWidget: String = "",''',
'''    val weatherApiKey: String = "",
    val weatherMode: String = "commercial",
    val sofaWidget: String = "",''',
"add weather mode to settings model")

p = A / "PbsTvSettingsVault.kt"
edit(p,
'''            weatherApiKey = WeatherApiKeyVault.read(context),
            sofaWidget = p.getString("sofa_widget", "") ?: "",''',
'''            weatherApiKey = WeatherApiKeyVault.read(context),
            weatherMode = p.getString("weather_mode", "commercial") ?: "commercial",
            sofaWidget = p.getString("sofa_widget", "") ?: "",''',
"read persisted weather mode")
edit(p,
'''            .putString("footballdata_team", value.footballdataTeam)
            .putBoolean("show_calendar", value.showCalendar)''',
'''            .putString("footballdata_team", value.footballdataTeam)
            .putString("weather_mode", value.weatherMode)
            .putBoolean("show_calendar", value.showCalendar)''',
"save weather mode")

p = A / "AppRoot.kt"
edit(p,
'''        .put("weather_api_key",settings.weatherApiKey.trim())
        .put("show_calendar",settings.showCalendar)''',
'''        .put("weather_api_key",settings.weatherApiKey.trim())
        .put("weather_mode",settings.weatherMode)
        .put("show_calendar",settings.showCalendar)''',
"sync weather mode to TV")

p = F / "PbsTvSettingsSheet.kt"
old = '''                    Text("CUACA • OPEN-METEO COMMERCIAL", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                    OutlinedTextField(draft.weatherApiKey,{draft=draft.copy(weatherApiKey=it.trim());weatherStatus=""},
                        Modifier.fillMaxWidth(),singleLine=true,label={Text("Open-Meteo Commercial API Key")},
                        visualTransformation=PasswordVisualTransformation(),enabled=!busy&&!weatherTesting)
                    TextButton(enabled=!weatherTesting&&!busy&&validWeatherApiKey(draft.weatherApiKey),onClick={
                        scope.launch {
                            weatherTesting=true
                            weatherStatus=try{withContext(Dispatchers.IO){testOpenMeteoKey(draft.weatherApiKey)}}
                            catch(e:Exception){"Tes Open-Meteo gagal: "+(e.message?:"Koneksi gagal")}
                            finally{weatherTesting=false}
                        }
                    }){Text(if(weatherTesting)"Menguji..." else "Test Weather API")}
                    if(weatherStatus.isNotBlank())Text(weatherStatus,style=MaterialTheme.typography.bodySmall)
                    Text("Untuk penggunaan PBS/perusahaan gunakan endpoint komersial dan API key. Data cuaca mengikuti lokasi GPS/kode pos jadwal sholat.",
                        style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)'''
new = '''                    Text("CUACA • OPEN-METEO", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        TextButton(onClick={draft=draft.copy(weatherMode="commercial");weatherStatus=""},enabled=!busy&&!weatherTesting) {
                            Text(if(draft.weatherMode=="commercial")"✓ Commercial" else "Commercial")
                        }
                        TextButton(onClick={draft=draft.copy(weatherMode="public");weatherStatus=""},enabled=!busy&&!weatherTesting) {
                            Text(if(draft.weatherMode=="public")"✓ Public" else "Public")
                        }
                    }
                    if(draft.weatherMode=="commercial") {
                        OutlinedTextField(draft.weatherApiKey,{draft=draft.copy(weatherApiKey=it.trim());weatherStatus=""},
                            Modifier.fillMaxWidth(),singleLine=true,label={Text("Open-Meteo Commercial API Key")},
                            visualTransformation=PasswordVisualTransformation(),enabled=!busy&&!weatherTesting)
                        TextButton(enabled=!weatherTesting&&!busy&&validWeatherApiKey(draft.weatherApiKey),onClick={
                            scope.launch {
                                weatherTesting=true
                                weatherStatus=try{withContext(Dispatchers.IO){testOpenMeteoKey(draft.weatherApiKey)}}
                                catch(e:Exception){"Tes Open-Meteo Commercial gagal: "+(e.message?:"Koneksi gagal")}
                                finally{weatherTesting=false}
                            }
                        }){Text(if(weatherTesting)"Menguji..." else "Test Commercial API")}
                        Text("Mode Commercial memerlukan lisensi dan API key. Untuk operasional PBS/perusahaan, gunakan mode ini.",
                            style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
                    } else {
                        TextButton(enabled=!weatherTesting&&!busy,onClick={
                            scope.launch {
                                weatherTesting=true
                                weatherStatus=try{withContext(Dispatchers.IO){testOpenMeteoPublic()}}
                                catch(e:Exception){"Tes Open-Meteo Public gagal: "+(e.message?:"Koneksi gagal")}
                                finally{weatherTesting=false}
                            }
                        }){Text(if(weatherTesting)"Menguji..." else "Test Public API (tanpa key)")}
                        Text("Mode Public tidak memerlukan API key dan hanya untuk penggunaan non-komersial/evaluasi. Jangan gunakan mode ini untuk operasional PBS/perusahaan tanpa persetujuan lisensi Open-Meteo.",
                            style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if(weatherStatus.isNotBlank())Text(weatherStatus,style=MaterialTheme.typography.bodySmall)
                    Text("Data cuaca mengikuti koordinat GPS/kode pos jadwal sholat. Weather data by Open-Meteo.com.",
                        style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)'''
edit(p, old, new, "add public and commercial weather controls")

# Do not block the whole Manager-to-TV sync when weather is enabled but a
# commercial key has not yet been entered. The TV must still show the weather
# card placeholder and Resource Center independently.
edit(p,
'''                        if(draft.showWeather&&!validWeatherApiKey(draft.weatherApiKey)) {status="Untuk penggunaan PBS, masukkan Open-Meteo Commercial API key sebelum mengaktifkan widget cuaca.";return@Button}
''',
"",
"allow widget sync without commercial weather key")
anchor = '''                        if(draft.weatherApiKey.isNotBlank()&&!validWeatherApiKey(draft.weatherApiKey)) {status="Format Open-Meteo Commercial API key tidak valid.";return@Button}'''
edit(p, anchor, anchor + '''
                        if(draft.weatherMode !in setOf("commercial","public")) {status="Mode cuaca tidak dikenal.";return@Button}''',
"validate weather mode")

# Public endpoint test: no API key, explicitly labelled non-commercial.
with p.open("a") as f:
    f.write(r'''

private fun testOpenMeteoPublic():String {
    val url="https://api.open-meteo.com/v1/forecast?latitude=-6.2088&longitude=106.8456&current=temperature_2m&timezone=Asia%2FJakarta"
    val c=java.net.URL(url).openConnection() as java.net.HttpURLConnection
    c.connectTimeout=10000
    c.readTimeout=15000
    try {
        val code=c.responseCode
        if(code!=200) {
            val detail=try{c.errorStream?.bufferedReader()?.use{it.readText()}?:""}catch(_:Exception) {""}
            throw IllegalStateException("HTTP "+code+(if(detail.isBlank())"" else " · "+detail.take(180)))
        }
        val root=JSONObject(c.inputStream.bufferedReader().use{it.readText()})
        val temp=root.optJSONObject("current")?.optDouble("temperature_2m",Double.NaN)?:Double.NaN
        require(!temp.isNaN()){"Respons Open-Meteo Public tidak memiliki temperature_2m."}
        return "Open-Meteo Public API aktif · uji Jakarta "+temp+"°C · non-komersial"
    } finally {
        c.disconnect()
    }
}
''')

# Bump Manager app version.
p = Path("app/build.gradle.kts")
s = p.read_text()
import re
s,n1 = re.subn(r"versionCode\\s*=\\s*51\\b", "versionCode = 52", s, count=1)
s,n2 = re.subn(r'versionName\\s*=\\s*"1\\.0\\.21"', 'versionName = "1.0.22"', s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager v1.0.22 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

checks = {
    "Weather mode is persisted in Manager settings": "weatherMode" in (F / "PbsTvSettings.kt").read_text() and "weather_mode" in (A / "PbsTvSettingsVault.kt").read_text(),
    "Weather mode is included in Manager-to-TV sync": '"weather_mode",settings.weatherMode' in (A / "AppRoot.kt").read_text(),
    "Manager has Commercial and Public mode choices": all(x in (F / "PbsTvSettingsSheet.kt").read_text() for x in ('weatherMode="commercial"','weatherMode="public"','Test Public API (tanpa key)')),
    "Public API test requires no key": "https://api.open-meteo.com/v1/forecast" in (F / "PbsTvSettingsSheet.kt").read_text() and "testOpenMeteoPublic()" in (F / "PbsTvSettingsSheet.kt").read_text(),
    "Weather enabled without key no longer blocks other settings sync": "draft.showWeather&&!validWeatherApiKey" not in (F / "PbsTvSettingsSheet.kt").read_text(),
    "Commercial API test and encrypted key vault retained": "testOpenMeteoKey" in (F / "PbsTvSettingsSheet.kt").read_text() and (A / "WeatherApiKeyVault.kt").is_file(),
    "Manager version 1.0.22": "versionCode = 52" in p.read_text() and 'versionName = "1.0.22"' in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.22 Manager patch checks failed")
