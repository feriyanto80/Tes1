from pathlib import Path
import re
F=Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
A=Path("app/src/main/kotlin/tv/cleanyour/app")
def edit(p,a,b,count=1):
    s=p.read_text();assert s.count(a)==count,(str(p),a[:120],s.count(a),count);p.write_text(s.replace(a,b))
# API key encrypted using a separate Android Keystore alias.
s=(A/"GeminiKeyVault.kt").read_text().replace("GeminiKeyVault","ApiFootballKeyVault").replace("pbs_secure_gemini_settings","pbs_secure_api_football_settings").replace("gemini_api_key_ciphertext","api_football_key_ciphertext").replace("pbs_manager_gemini_api_key_v1","pbs_manager_api_football_key_v1").replace("PBSGeminiVault","PBSApiFootballVault").replace("Gemini API key","API-Football API key").replace("saved Gemini key","saved API-Football key")
s=s.replace('[A-Za-z0-9._-]{20,512}','[A-Za-z0-9_-]{16,128}')
(A/"ApiFootballKeyVault.kt").write_text(s)
p=F/"PbsTvSettings.kt"
edit(p,'    val footballSource: String = "fotmob",','''    val footballSource: String = "fotmob",
    val apiFootballKey: String = "",
    val apiFootballTeam: String = "",
    val sofaWidget: String = "",''')
p=A/"PbsTvSettingsVault.kt"
edit(p,'            footballSource = p.getString("football_source", "fotmob") ?: "fotmob",','''            footballSource = p.getString("football_source", "fotmob") ?: "fotmob",
            apiFootballKey = ApiFootballKeyVault.read(context),
            apiFootballTeam = p.getString("api_football_team", "") ?: "",
            sofaWidget = p.getString("sofa_widget", "") ?: "",''')
edit(p,'    fun write(context: Context, value: PbsTvSettings) {','''    fun write(context: Context, value: PbsTvSettings) {
        if(value.apiFootballKey.isBlank()) ApiFootballKeyVault.clear(context)
        else ApiFootballKeyVault.write(context,value.apiFootballKey,"gemini-2.5-flash")''')
edit(p,'            .putString("football_source", value.footballSource)','''            .putString("football_source", value.footballSource)
            .putString("api_football_team", value.apiFootballTeam)
            .putString("sofa_widget", value.sofaWidget)''')
p=A/"AppRoot.kt"
edit(p,'require(settings.footballSource == "fotmob" || settings.footballSource == "gemini")','require(settings.footballSource in setOf("fotmob","gemini","api-football","auto","sofascore"))')
edit(p,'        .put("football_source", settings.footballSource)','''        .put("football_source", settings.footballSource)
        .put("api_football_key",settings.apiFootballKey.trim())
        .put("api_football_team",settings.apiFootballTeam.trim())
        .put("sofa_widget",settings.sofaWidget.trim())''')
edit(p,'    if (settings.teamId.isNotBlank()) json.put("team_id", settings.teamId.trim())','    if (settings.teamId.isNotBlank() || settings.teamName.isNotBlank()) json.put("team_id", settings.teamId.trim())')
s=p.read_text().replace('code>=29) {"Update Launcher TV ke 3.7.4 melalui Manager','code>=30) {"Update Launcher TV ke 3.7.5 melalui Manager')
p.write_text(s)
# Provider key test and team search are explicit user actions, never a background poll.
p=F/"PbsTvSettingsSheet.kt"
edit(p,'    var teams by remember { mutableStateOf<List<FotMobTeam>>(emptyList()) }\n    var searching by remember { mutableStateOf(false) }','''    var teams by remember { mutableStateOf<List<FotMobTeam>>(emptyList()) }
    var searching by remember { mutableStateOf(false) }
    var teamsFromApi by remember { mutableStateOf(false) }
    var apiTesting by remember { mutableStateOf(false) }
    var apiStatus by remember { mutableStateOf("") }''')
old='''                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(draft.footballSource == "fotmob", { draft = draft.copy(footballSource = "fotmob") }, label = { Text("FotMob") })
                        FilterChip(draft.footballSource == "gemini", { draft = draft.copy(footballSource = "gemini") }, label = { Text("Gemini AI") })
                    }'''
edit(p,old,"")
edit(p,'                    Text("JADWAL BOLA", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)','''                    Text("JADWAL BOLA", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                    Text("Sumber jadwal")
                    listOf(listOf("auto" to "Automatic","api-football" to "API-Football"),
                        listOf("fotmob" to "FotMob","gemini" to "Gemini AI"),
                        listOf("sofascore" to "Sofascore Widget")).forEach { options ->
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            options.forEach { (id,label) ->
                                FilterChip(draft.footballSource==id,{
                                    draft=draft.copy(footballSource=id);teams=emptyList();status=""
                                },label={Text(label)},enabled=!busy&&!searching)
                            }
                        }
                    }
                    if(draft.footballSource=="auto" || draft.footballSource=="api-football") {
                        OutlinedTextField(draft.apiFootballKey,{draft=draft.copy(apiFootballKey=it.trim());apiStatus=""},
                            Modifier.fillMaxWidth(),singleLine=true,label={Text("API-Football API Key")},
                            visualTransformation=PasswordVisualTransformation(),enabled=!busy&&!apiTesting&&!searching)
                        TextButton(enabled=!apiTesting&&!busy&&validPbsApiKey(draft.apiFootballKey),onClick={
                            scope.launch {
                                apiTesting=true
                                apiStatus=try{withContext(Dispatchers.IO){testPbsApiFootball(draft.apiFootballKey)}}
                                catch(e:Exception){"Tes API gagal: "+(e.message?:"Koneksi gagal")}
                                finally{apiTesting=false}
                            }
                        }){Text(if(apiTesting)"Menguji..." else "Test API & cek kuota")}
                        if(apiStatus.isNotBlank())Text(apiStatus,style=MaterialTheme.typography.bodySmall)
                        if(draft.apiFootballTeam.isNotBlank())Text("ID tim API-Football: "+draft.apiFootballTeam,style=MaterialTheme.typography.bodySmall)
                        Text("Cari dan pilih tim dengan API-Football setelah memasukkan key. Automatic mengizinkan fallback ke Gemini/FotMob yang terkonfigurasi.",style=MaterialTheme.typography.bodySmall)
                    }
                    if(draft.footballSource=="sofascore"){
                        OutlinedTextField(draft.sofaWidget,{draft=draft.copy(sofaWidget=it.trim())},Modifier.fillMaxWidth(),
                            label={Text("URL embed resmi Sofascore")},singleLine=true)
                        Text("Salin URL src dari kode iframe widget resmi. Buka widget dengan OK di kartu bola TV.",style=MaterialTheme.typography.bodySmall)
                    }''')
edit(p,'                                    teams = withContext(Dispatchers.IO) { searchFotMobTeams(teamQuery.trim()) }','''                                    teamsFromApi = draft.footballSource == "api-football" ||
                                        (draft.footballSource == "auto" && validPbsApiKey(draft.apiFootballKey))
                                    status = if(teamsFromApi) "Mencari tim di API-Football..." else "Mencari tim di FotMob..."
                                    val apiKey=draft.apiFootballKey
                                    teams = withContext(Dispatchers.IO) {
                                        if(teamsFromApi) searchPbsApiTeams(teamQuery.trim(),apiKey) else searchFotMobTeams(teamQuery.trim())
                                    }''')
edit(p,'                                    draft = draft.copy(teamId = t.id, teamName = t.name, teamLeague = t.league)','''                                    val same=draft.teamName.equals(t.name,ignoreCase=true)
                                    draft = if(teamsFromApi) draft.copy(apiFootballTeam=t.id,teamId=if(same)draft.teamId else "",teamName=t.name,teamLeague=t.league)
                                    else draft.copy(teamId=t.id,apiFootballTeam=if(same)draft.apiFootballTeam else "",teamName=t.name,teamLeague=t.league)''')
edit(p,'                    if (draft.teamName.isNotBlank()) Text("Tim aktif: " + draft.teamName +','''                    if(draft.footballSource=="gemini" || draft.footballSource=="auto") {
                        TextButton(enabled=teamQuery.trim().length>=3&&!busy&&!searching,onClick={
                            val name=teamQuery.trim().take(120)
                            if(!name.equals(draft.teamName,ignoreCase=true))
                                draft=draft.copy(teamName=name,teamId="",apiFootballTeam="",teamLeague="")
                            teams=emptyList();status="Nama tim disimpan untuk Gemini."
                        }){Text("Gunakan nama tim untuk Gemini")}
                    }
                    if (draft.teamName.isNotBlank()) Text("Tim aktif: " + draft.teamName +''')
old='''                    Text(
                        if (draft.footballSource == "fotmob") "Jika FotMob menolak akses atau membatasi permintaan, pilih Gemini AI untuk tim yang sudah dipilih."
                        else "Gemini menggunakan API key Anda dan Google Search; hasil serta kuota mengikuti layanan Gemini.",
                        style = MaterialTheme.typography.bodySmall
                    )'''
edit(p,old,'''                    if(draft.footballSource=="auto" || draft.footballSource=="gemini")
                        Text("Gemini memakai Google Search dan kuota key Anda; hasil AI dapat keliru.",style=MaterialTheme.typography.bodySmall)''')
edit(p,'                    enabled = !busy && !(draft.footballSource == "gemini" && !geminiKeyPresent),','                    enabled = !busy && !apiTesting && !searching && !(draft.footballSource == "gemini" && !geminiKeyPresent),')
edit(p,'                        val offsets = draft.prayerOffsets.map { it.toIntOrNull() ?: 0 }','''                        if(draft.apiFootballKey.isNotBlank()&&!validPbsApiKey(draft.apiFootballKey)) {status="Format API-Football key tidak valid.";return@Button}
                        if(draft.footballSource=="api-football"&&(!validPbsApiKey(draft.apiFootballKey)||draft.apiFootballTeam.isBlank())) {status="Masukkan key dan pilih tim API-Football.";return@Button}
                        if(draft.sofaWidget.isNotBlank()&&!validPbsSofaUrl(draft.sofaWidget)) {status="URL harus dari widgets.sofascore.com/embed/...";return@Button}
                        if(draft.footballSource=="sofascore"&&!validPbsSofaUrl(draft.sofaWidget)){status="Masukkan URL embed resmi Sofascore.";return@Button}
                        if(draft.footballSource=="fotmob"&&draft.teamName.isNotBlank()&&draft.teamId.isBlank()){status="Pilih tim FotMob melalui pencarian.";return@Button}
                        val offsets = draft.prayerOffsets.map { it.toIntOrNull() ?: 0 }''')
with p.open("a") as f:f.write(r'''
private fun validPbsApiKey(key:String)=key.matches(Regex("[A-Za-z0-9_-]{16,128}"))
private fun validPbsSofaUrl(value:String):Boolean=runCatching {
    val u=java.net.URI(value)
    u.scheme.equals("https",true)&&u.host.equals("widgets.sofascore.com",true)&&u.userInfo==null&&
        (u.port==-1||u.port==443)&&u.path.matches(Regex("/(?:[a-zA-Z-]{2,8}/)?embed/.*"))&&value.length<=2048
}.getOrDefault(false)
private fun pbsApiFootballRequest(path:String,key:String):JSONObject{
    require(validPbsApiKey(key)){"API key belum valid."}
    val c=URL("https://v3.football.api-sports.io/"+path).openConnection() as HttpURLConnection
    c.instanceFollowRedirects=false
    c.connectTimeout=10000;c.readTimeout=15000;c.setRequestProperty("x-apisports-key",key)
    try{
        val code=c.responseCode
        require(code==200){"API-Football HTTP "+code}
        val bytes=c.inputStream.use { input ->
            val out=java.io.ByteArrayOutputStream();val buffer=ByteArray(8192)
            while(true){val n=input.read(buffer);if(n<0)break;require(out.size()+n<=2*1024*1024){"Respons terlalu besar."};out.write(buffer,0,n)}
            out.toByteArray()
        }
        val json=JSONObject(String(bytes,Charsets.UTF_8))
        val errors=json.opt("errors")
        require(!((errors is JSONObject&&errors.length()>0)||(errors is JSONArray&&errors.length()>0))){"API-Football menolak permintaan. Periksa key, paket, dan kuota."}
        return json
    }finally{c.disconnect()}
}
private fun testPbsApiFootball(key:String):String{
    val data=pbsApiFootballRequest("status",key).optJSONObject("response") ?: error("Respons status tidak valid.")
    val subscription=data.optJSONObject("subscription")
    val req=data.optJSONObject("requests")
    require(subscription?.optBoolean("active",false)==true){"Akun atau paket belum aktif."}
    return "API aktif · "+(subscription.optString("plan",""))+" · Kuota "+(req?.optInt("current",0)?:0)+"/"+(req?.optInt("limit_day",0)?:0)
}
private fun searchPbsApiTeams(term:String,key:String):List<FotMobTeam>{
    val data=pbsApiFootballRequest("teams?search="+URLEncoder.encode(term,"UTF-8"),key).optJSONArray("response")
        ?: error("Data tim tidak tersedia.")
    val out=ArrayList<FotMobTeam>()
    for(i in 0 until data.length()){
        val team=data.optJSONObject(i)?.optJSONObject("team")?:continue
        val id=team.optString("id")
        if(id.matches(Regex("[0-9]{1,10}")))out.add(FotMobTeam(id,team.optString("name"),team.optString("country")))
    }
    return out.distinctBy{it.id}.take(30)
}
''')
# Ensure compilation-friendly nullable status.
s=p.read_text().replace('subscription.optString("plan","")','subscription?.optString("plan","").orEmpty()')
p.write_text(s)
p=Path("app/build.gradle.kts");s=p.read_text()
s,n=re.subn(r"versionCode\s*=\s*49\b","versionCode = 50",s,count=1);assert n==1
s,n=re.subn(r'versionName\s*=\s*"1\.0\.19"','versionName = "1.0.20"',s,count=1);assert n==1
p.write_text(s)
print("PASS: Manager 1.0.20; API key vault/test; distinct team IDs; source sync; official Sofascore embed configuration")
