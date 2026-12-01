from pathlib import Path
import re

F = Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
A = Path("app/src/main/kotlin/tv/cleanyour/app")
def edit(p, old, new, label, count=1):
    s=p.read_text()
    n=s.count(old)
    if n!=count: raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    p.write_text(s.replace(old,new,count))

# ---------------------------------------------------------------------------
# 1. Encrypted Footballdata.io key vault on Manager; TV receives key only in
#    the existing authenticated ADB settings bundle.
# ---------------------------------------------------------------------------
s=(A/"ApiFootballKeyVault.kt").read_text()
s=s.replace("ApiFootballKeyVault","FootballdataKeyVault")
s=s.replace("pbs_secure_api_football_settings","pbs_secure_footballdata_settings")
s=s.replace("api_football_key_ciphertext","footballdata_api_key_ciphertext")
s=s.replace("pbs_manager_api_football_key_v1","pbs_manager_footballdata_api_key_v1")
s=s.replace("PBSApiFootballVault","PBSFootballdataVault")
s=s.replace("API-Football API key","FootballData.io API key")
s=s.replace("saved API-Football key","saved FootballData.io key")
s=s.replace('[A-Za-z0-9_-]{16,128}','[A-Za-z0-9_-]{16,256}')
(A/"FootballdataKeyVault.kt").write_text(s)

# Separate encrypted vault for the commercial Open-Meteo credential.
s=(A/"ApiFootballKeyVault.kt").read_text()
s=s.replace("ApiFootballKeyVault","WeatherApiKeyVault")
s=s.replace("pbs_secure_api_football_settings","pbs_secure_open_meteo_settings")
s=s.replace("api_football_key_ciphertext","open_meteo_api_key_ciphertext")
s=s.replace("pbs_manager_api_football_key_v1","pbs_manager_open_meteo_key_v1")
s=s.replace("PBSApiFootballVault","PBSOpenMeteoVault")
s=s.replace("API-Football API key","Open-Meteo Commercial API key")
s=s.replace("saved API-Football key","saved Open-Meteo key")
s=s.replace('[A-Za-z0-9_-]{16,128}','[A-Za-z0-9_-]{16,256}')
(A/"WeatherApiKeyVault.kt").write_text(s)

# ---------------------------------------------------------------------------
# 2. Settings model, encrypted vault read/write and Manager-to-TV sync payload.
# ---------------------------------------------------------------------------
p=F/"PbsTvSettings.kt"
edit(p,
'''    val apiFootballKey: String = "",
    val apiFootballTeam: String = "",
    val sofaWidget: String = "",''',
'''    val apiFootballKey: String = "",
    val apiFootballTeam: String = "",
    val footballdataKey: String = "",
    val footballdataTeam: String = "",
    val weatherApiKey: String = "",
    val sofaWidget: String = "",
    val showCalendar: Boolean = true,
    val showWeather: Boolean = false,
    val showResourceCenter: Boolean = false,''',
"settings model fields")

p=A/"PbsTvSettingsVault.kt"
edit(p,
'''            apiFootballKey = ApiFootballKeyVault.read(context),
            apiFootballTeam = p.getString("api_football_team", "") ?: "",
            sofaWidget = p.getString("sofa_widget", "") ?: "",''',
'''            apiFootballKey = ApiFootballKeyVault.read(context),
            apiFootballTeam = p.getString("api_football_team", "") ?: "",
            footballdataKey = FootballdataKeyVault.read(context),
            footballdataTeam = p.getString("footballdata_team", "") ?: "",
            weatherApiKey = WeatherApiKeyVault.read(context),
            sofaWidget = p.getString("sofa_widget", "") ?: "",
            showCalendar = p.getBoolean("show_calendar", true),
            showWeather = p.getBoolean("show_weather", false),
            showResourceCenter = p.getBoolean("show_resource_center", false),''',
"read FootballData key and widget preferences")
edit(p,
'''        if(value.apiFootballKey.isBlank()) ApiFootballKeyVault.clear(context)
        else ApiFootballKeyVault.write(context,value.apiFootballKey,"gemini-2.5-flash")''',
'''        if(value.apiFootballKey.isBlank()) ApiFootballKeyVault.clear(context)
        else ApiFootballKeyVault.write(context,value.apiFootballKey,"gemini-2.5-flash")
        if(value.footballdataKey.isBlank()) FootballdataKeyVault.clear(context)
        else FootballdataKeyVault.write(context,value.footballdataKey,"gemini-2.5-flash")
        if(value.weatherApiKey.isBlank()) WeatherApiKeyVault.clear(context)
        else WeatherApiKeyVault.write(context,value.weatherApiKey,"open-meteo-commercial")''',
"encrypt FootballData key on save")
edit(p,
'''            .putString("api_football_team", value.apiFootballTeam)
            .putString("sofa_widget", value.sofaWidget)''',
'''            .putString("api_football_team", value.apiFootballTeam)
            .putString("footballdata_team", value.footballdataTeam)
            .putBoolean("show_calendar", value.showCalendar)
            .putBoolean("show_weather", value.showWeather)
            .putBoolean("show_resource_center", value.showResourceCenter)
            .putString("sofa_widget", value.sofaWidget)''',
"persist widget toggles and FootballData team")

p=A/"AppRoot.kt"
edit(p,
'''require(settings.footballSource in setOf("fotmob","gemini","api-football","auto","sofascore"))''',
'''require(settings.footballSource in setOf("fotmob","gemini","api-football","auto","sofascore","footballdata"))''',
"accept FootballData source")
edit(p,
'''        .put("api_football_key",settings.apiFootballKey.trim())
        .put("api_football_team",settings.apiFootballTeam.trim())
        .put("sofa_widget",settings.sofaWidget.trim())''',
'''        .put("api_football_key",settings.apiFootballKey.trim())
        .put("api_football_team",settings.apiFootballTeam.trim())
        .put("footballdata_key",settings.footballdataKey.trim())
        .put("footballdata_team",settings.footballdataTeam.trim())
        .put("weather_api_key",settings.weatherApiKey.trim())
        .put("show_calendar",settings.showCalendar)
        .put("show_weather",settings.showWeather)
        .put("show_resource_center",settings.showResourceCenter)
        .put("sofa_widget",settings.sofaWidget.trim())''',
"sync FootballData and five widget preferences")

# ---------------------------------------------------------------------------
# 3. Manager UI: FootballData source/key/usage test/team search and individual
#    visibility switches for calendar, weather and Resource Center.
# ---------------------------------------------------------------------------
p=F/"PbsTvSettingsSheet.kt"
edit(p,
'''    var teamsFromApi by remember { mutableStateOf(false) }
    var apiTesting by remember { mutableStateOf(false) }
    var apiStatus by remember { mutableStateOf("") }''',
'''    var teamsFromApi by remember { mutableStateOf(false) }
    var teamsFromFootballdata by remember { mutableStateOf(false) }
    var apiTesting by remember { mutableStateOf(false) }
    var apiStatus by remember { mutableStateOf("") }
    var fdApiTesting by remember { mutableStateOf(false) }
    var fdApiStatus by remember { mutableStateOf("") }
    var weatherTesting by remember { mutableStateOf(false) }
    var weatherStatus by remember { mutableStateOf("") }''',
"Manager FootballData state")

old='''                    listOf(listOf("auto" to "Automatic","api-football" to "API-Football"),
                        listOf("fotmob" to "FotMob","gemini" to "Gemini AI"),
                        listOf("sofascore" to "Sofascore Widget")).forEach { options ->'''
new='''                    listOf(listOf("auto" to "Automatic","footballdata" to "FootballData.io"),
                        listOf("api-football" to "API-Football","fotmob" to "FotMob"),
                        listOf("gemini" to "Gemini AI","sofascore" to "Sofascore Widget")).forEach { options ->'''
edit(p,old,new,"add FootballData source selector")

anchor='''                    if(draft.footballSource=="sofascore"){'''
fd_ui='''                    if(draft.footballSource=="auto" || draft.footballSource=="footballdata") {
                        OutlinedTextField(draft.footballdataKey,{draft=draft.copy(footballdataKey=it.trim());fdApiStatus=""},
                            Modifier.fillMaxWidth(),singleLine=true,label={Text("FootballData.io API Key")},
                            visualTransformation=PasswordVisualTransformation(),enabled=!busy&&!fdApiTesting&&!searching)
                        TextButton(enabled=!fdApiTesting&&!busy&&validFootballdataKey(draft.footballdataKey),onClick={
                            scope.launch {
                                fdApiTesting=true
                                fdApiStatus=try{withContext(Dispatchers.IO){testFootballdataKey(draft.footballdataKey)}}
                                catch(e:Exception){"Tes FootballData.io gagal: "+(e.message?:"Koneksi gagal")}
                                finally{fdApiTesting=false}
                            }
                        }){Text(if(fdApiTesting)"Menguji..." else "Test FootballData.io & cek kuota")}
                        if(fdApiStatus.isNotBlank())Text(fdApiStatus,style=MaterialTheme.typography.bodySmall)
                        if(draft.footballdataTeam.isNotBlank())Text("ID tim FootballData.io: "+draft.footballdataTeam,style=MaterialTheme.typography.bodySmall)
                        Text("FootballData.io memakai Bearer API key. Automatic mencoba FootballData.io terlebih dahulu, lalu provider lain yang telah dikonfigurasi.",style=MaterialTheme.typography.bodySmall)
                    }
'''
edit(p,anchor,fd_ui+anchor,"FootballData key and quota UI")

# Team search chooses the selected provider, preferring FootballData.io in Automatic.
old='''                                    teamsFromApi = draft.footballSource == "api-football" ||
                                        (draft.footballSource == "auto" && validPbsApiKey(draft.apiFootballKey))
                                    status = if(teamsFromApi) "Mencari tim di API-Football..." else "Mencari tim di FotMob..."
                                    val apiKey=draft.apiFootballKey
                                    teams = withContext(Dispatchers.IO) {
                                        if(teamsFromApi) searchPbsApiTeams(teamQuery.trim(),apiKey) else searchFotMobTeams(teamQuery.trim())
                                    }'''
new='''                                    teamsFromFootballdata = draft.footballSource == "footballdata" ||
                                        (draft.footballSource == "auto" && validFootballdataKey(draft.footballdataKey))
                                    teamsFromApi = !teamsFromFootballdata && (draft.footballSource == "api-football" ||
                                        (draft.footballSource == "auto" && validPbsApiKey(draft.apiFootballKey)))
                                    status = if(teamsFromFootballdata) "Mencari tim di FootballData.io..."
                                        else if(teamsFromApi) "Mencari tim di API-Football..." else "Mencari tim di FotMob..."
                                    val apiKey=draft.apiFootballKey
                                    val fdKey=draft.footballdataKey
                                    teams = withContext(Dispatchers.IO) {
                                        if(teamsFromFootballdata) searchFootballdataTeams(teamQuery.trim(),fdKey)
                                        else if(teamsFromApi) searchPbsApiTeams(teamQuery.trim(),apiKey)
                                        else searchFotMobTeams(teamQuery.trim())
                                    }'''
edit(p,old,new,"search teams from selected provider")

old='''                                    val same=draft.teamName.equals(t.name,ignoreCase=true)
                                    draft = if(teamsFromApi) draft.copy(apiFootballTeam=t.id,teamId=if(same)draft.teamId else "",teamName=t.name,teamLeague=t.league)
                                    else draft.copy(teamId=t.id,apiFootballTeam=if(same)draft.apiFootballTeam else "",teamName=t.name,teamLeague=t.league)'''
new='''                                    val same=draft.teamName.equals(t.name,ignoreCase=true)
                                    draft = when {
                                        teamsFromFootballdata -> draft.copy(footballdataTeam=t.id,
                                            teamId=if(same)draft.teamId else "",apiFootballTeam=if(same)draft.apiFootballTeam else "",
                                            teamName=t.name,teamLeague=t.league)
                                        teamsFromApi -> draft.copy(apiFootballTeam=t.id,teamId=if(same)draft.teamId else "",
                                            footballdataTeam=if(same)draft.footballdataTeam else "",teamName=t.name,teamLeague=t.league)
                                        else -> draft.copy(teamId=t.id,apiFootballTeam=if(same)draft.apiFootballTeam else "",
                                            footballdataTeam=if(same)draft.footballdataTeam else "",teamName=t.name,teamLeague=t.league)
                                    }'''
edit(p,old,new,"persist provider-specific team ID")

# Add the remaining independent Home widget switches. Prayer and football retain their
# existing switches, so each of the five cards has exactly one control.
anchor='''                    Spacer(Modifier.height(4.dp))
                    Text("JADWAL SHOLAT", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)'''
widgets='''                    Spacer(Modifier.height(4.dp))
                    Text("WIDGET HOME", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan kalender", Modifier.weight(1f))
                        Switch(draft.showCalendar, { draft = draft.copy(showCalendar = it) })
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan cuaca hari ini", Modifier.weight(1f))
                        Switch(draft.showWeather, { draft = draft.copy(showWeather = it) })
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan Resource Center", Modifier.weight(1f))
                        Switch(draft.showResourceCenter, { draft = draft.copy(showResourceCenter = it) })
                    }
                    Text("Cuaca mengikuti koordinat GPS/kode pos jadwal sholat. Resource Center menampilkan CPU, RAM dan status thermal Android.",
                        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(4.dp))
                    Text("CUACA • OPEN-METEO COMMERCIAL", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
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
                        style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(4.dp))
                    Text("JADWAL SHOLAT", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)'''
edit(p,anchor,widgets,"add calendar weather and resource switches")
edit(p,'Text("Tampilkan kartu bola", Modifier.weight(1f))','Text("Tampilkan widget jadwal bola", Modifier.weight(1f))',"rename football toggle")
edit(p,'Text("Tampilkan kartu sholat", Modifier.weight(1f))','Text("Tampilkan widget Sholat & Adzan", Modifier.weight(1f))',"rename prayer widget toggle")

# Save-time validation: explicit FootballData mode requires both API key and team ID.
anchor='''                        if(draft.apiFootballKey.isNotBlank()&&!validPbsApiKey(draft.apiFootballKey)) {status="Format API-Football key tidak valid.";return@Button}'''
fd_validation='''                        if(draft.footballdataKey.isNotBlank()&&!validFootballdataKey(draft.footballdataKey)) {status="Format FootballData.io key tidak valid.";return@Button}
                        if(draft.weatherApiKey.isNotBlank()&&!validWeatherApiKey(draft.weatherApiKey)) {status="Format Open-Meteo Commercial API key tidak valid.";return@Button}
                        if(draft.showWeather&&!validWeatherApiKey(draft.weatherApiKey)) {status="Untuk penggunaan PBS, masukkan Open-Meteo Commercial API key sebelum mengaktifkan widget cuaca.";return@Button}
                        if(draft.footballSource=="footballdata"&&(!validFootballdataKey(draft.footballdataKey)||!draft.footballdataTeam.matches(Regex("[0-9]{1,12}")))) {status="Masukkan key dan pilih tim FootballData.io.";return@Button}
'''
edit(p,anchor,fd_validation+anchor,"validate FootballData configuration")

# ---------------------------------------------------------------------------
# 4. FootballData.io API test and team lookup, using documented endpoints:
#    /account/usage and /search?q=...&type=teams.
# ---------------------------------------------------------------------------
with p.open("a") as f:
    f.write(r'''

private fun validWeatherApiKey(key:String)=key.matches(Regex("[A-Za-z0-9_-]{16,256}"))

private fun testOpenMeteoKey(key:String):String{
    require(validWeatherApiKey(key)){"Open-Meteo Commercial API key belum valid."}
    val url="https://customer-api.open-meteo.com/v1/forecast?latitude=-6.2088&longitude=106.8456&current=temperature_2m&timezone=Asia%2FJakarta&apikey="+java.net.URLEncoder.encode(key,"UTF-8")
    val c=java.net.URL(url).openConnection() as java.net.HttpURLConnection
    c.connectTimeout=10000;c.readTimeout=15000
    try{
        val code=c.responseCode
        if(code!=200){
            val detail=try{c.errorStream?.bufferedReader()?.use{it.readText()}?:""}catch(_:Exception){""}
            throw IllegalStateException("HTTP "+code+(if(detail.isBlank())"" else " · "+detail.take(180)))
        }
        val root=JSONObject(c.inputStream.bufferedReader().use{it.readText()})
        val temp=root.optJSONObject("current")?.optDouble("temperature_2m",Double.NaN)?:Double.NaN
        require(!temp.isNaN()){"Respons cuaca tidak memiliki temperature_2m."}
        return "Open-Meteo Commercial aktif · uji Jakarta "+temp+"°C"
    }finally{c.disconnect()}
}

private fun validFootballdataKey(key:String)=key.matches(Regex("[A-Za-z0-9_-]{16,256}"))

private fun footballdataRequest(path:String,key:String):JSONObject{
    require(validFootballdataKey(key)){"FootballData.io API key belum valid."}
    val c=java.net.URL("https://footballdata.io/api/v1/"+path).openConnection() as java.net.HttpURLConnection
    c.instanceFollowRedirects=false
    c.connectTimeout=10000;c.readTimeout=15000
    c.setRequestProperty("Authorization","Bearer "+key)
    c.setRequestProperty("Accept","application/json")
    try{
        val code=c.responseCode
        require(code==200){"FootballData.io HTTP "+code}
        val bytes=c.inputStream.use { input ->
            val out=java.io.ByteArrayOutputStream();val buffer=ByteArray(8192)
            while(true){
                val n=input.read(buffer);if(n<0)break
                require(out.size()+n<=2*1024*1024){"Respons FootballData.io terlalu besar."}
                out.write(buffer,0,n)
            }
            out.toByteArray()
        }
        val json=JSONObject(String(bytes,Charsets.UTF_8))
        require(json.optBoolean("success",false)){
            val error=json.optJSONObject("error")
            "FootballData.io: "+(error?.optString("message","API menolak permintaan.")?:"API menolak permintaan.")
        }
        return json
    }finally{c.disconnect()}
}

private fun testFootballdataKey(key:String):String{
    val root=footballdataRequest("account/usage",key)
    val data=root.optJSONObject("data")?:error("Respons usage tidak valid.")
    val account=data.optJSONObject("api_key")?:error("Data API key tidak ditemukan.")
    val usage=data.optJSONObject("usage")?:error("Data kuota tidak ditemukan.")
    val status=account.optString("status","")
    require(status.equals("active",true)){"API key berstatus "+status+"."}
    val plan=account.optString("plan",root.optJSONObject("meta")?.optString("plan","unknown")?:"unknown")
    val used=usage.optInt("requests_used",0)
    val limit=usage.optInt("requests_limit",0)
    val remaining=usage.optInt("requests_remaining",(limit-used).coerceAtLeast(0))
    return "FootballData.io aktif · "+plan+" · "+used+"/"+limit+" request/bulan · tersisa "+remaining
}

private fun searchFootballdataTeams(term:String,key:String):List<FotMobTeam>{
    val root=footballdataRequest("search?q="+java.net.URLEncoder.encode(term,"UTF-8")+"&type=teams&limit=20",key)
    val results=root.optJSONObject("data")?.optJSONObject("results")
    val data=results?.optJSONArray("teams")?:error("Daftar tim FootballData.io tidak tersedia.")
    val out=ArrayList<FotMobTeam>()
    for(i in 0 until data.length()){
        val team=data.optJSONObject(i)?:continue
        val id=team.optString("team_id")
        if(id.matches(Regex("[0-9]{1,12}"))){
            val name=team.optString("team_name",team.optString("name",""))
            if(name.isNotBlank())out.add(FotMobTeam(id,name,team.optString("country","")))
        }
    }
    return out.distinctBy{it.id}.take(25)
}
''')

# ---------------------------------------------------------------------------
# 5. Version and release checks.
# ---------------------------------------------------------------------------
p=Path("app/build.gradle.kts")
s=p.read_text()
s,n1=re.subn(r"versionCode\s*=\s*50\b","versionCode = 51",s,count=1)
s,n2=re.subn(r'versionName\s*=\s*"1\.0\.20"','versionName = "1.0.21"',s,count=1)
if n1!=1 or n2!=1: raise RuntimeError(f"Manager version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

sheet_path=F/"PbsTvSettingsSheet.kt"
checks={
    "encrypted Footballdata key vault": (A/"FootballdataKeyVault.kt").is_file(),
    "encrypted commercial weather key vault": (A/"WeatherApiKeyVault.kt").is_file(),
    "Manager sync contains all widget toggles and API credentials": all(x in (A/"AppRoot.kt").read_text() for x in ("footballdata_key","footballdata_team","weather_api_key","show_calendar","show_weather","show_resource_center")),
    "Manager UI contains all five widget controls": all(x in sheet_path.read_text() for x in ("Tampilkan widget jadwal bola","Tampilkan widget Sholat & Adzan","Tampilkan kalender","Tampilkan cuaca hari ini","Tampilkan Resource Center")),
    "FootballData usage test and team search": all(x in sheet_path.read_text() for x in ("testFootballdataKey","searchFootballdataTeams","account/usage","type=teams")),
    "Commercial weather API key and test": all(x in sheet_path.read_text() for x in ("weatherApiKey","testOpenMeteoKey","customer-api.open-meteo.com","validWeatherApiKey")),
    "Manager version 1.0.21": "versionCode = 51" in Path("app/build.gradle.kts").read_text() and 'versionName = "1.0.21"' in Path("app/build.gradle.kts").read_text(),
}
for name,ok in checks.items(): print(("PASS" if ok else "FAIL")+": "+name)
if not all(checks.values()): raise SystemExit("PBS v1.0.21 Manager patch checks failed")
