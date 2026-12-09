package tv.cleanyour.feature.launcher

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.net.URL
import javax.net.ssl.HttpsURLConnection
import org.json.JSONObject
import java.io.ByteArrayOutputStream

private const val CCTV_BASE = "https://cctv.pbsgroup.id"
private val cameraHex = Regex("[a-f0-9]{64}")
private data class ViewerSession(val cookie: String, val csrf: String)
private data class CameraEntry(val id: String, val name: String, val site: String)
private data class CctvReply(val data: JSONObject, val cookie: String)
private class CctvFailure(val code: String): Exception(code)

private fun cctvCall(path: String, body: JSONObject? = null, session: ViewerSession? = null): CctvReply {
    require(path in setOf("/api/login","/api/state","/api/logout"))
    val c = URL(CCTV_BASE + path).openConnection() as HttpsURLConnection
    c.instanceFollowRedirects = false
    c.connectTimeout = 8000
    c.readTimeout = 12000
    c.useCaches = false
    c.setRequestProperty("Accept","application/json")
    if(session != null) {
        c.setRequestProperty("Cookie",session.cookie)
        if(body != null) c.setRequestProperty("x-csrf-token",session.csrf)
    }
    try {
        if(body != null) {
            c.requestMethod = "POST"
            c.doOutput = true
            c.setRequestProperty("Content-Type","application/json")
            val b=body.toString().toByteArray(Charsets.UTF_8)
            c.setFixedLengthStreamingMode(b.size)
            c.outputStream.use { it.write(b) }
        }
        val status=c.responseCode
        if(status != 200) throw CctvFailure("HTTP $status")
        val out=ByteArrayOutputStream()
        c.inputStream.use { input ->
            val buffer=ByteArray(8192)
            while(true) {
                val n=input.read(buffer)
                if(n<0) break
                if(out.size()+n>4*1024*1024) throw CctvFailure("RESPONS_TERLALU_BESAR")
                out.write(buffer,0,n)
            }
        }
        var cookie=""
        c.headerFields.forEach { (key, values) ->
            if(key?.equals("Set-Cookie",ignoreCase=true)==true) {
                values.orEmpty().forEach { value ->
                    val candidate=value.substringBefore(';')
                    if(candidate.matches(Regex("pbs_session=[a-f0-9]{64}"))) cookie=candidate
                }
            }
        }
        val data=try { JSONObject(out.toString("UTF-8")) }
        catch(e:org.json.JSONException) { throw CctvFailure("RESPONS_BUKAN_JSON") }
        return CctvReply(data,cookie)
    } finally { c.disconnect() }
}

private fun registry(session: ViewerSession): List<CameraEntry> {
    val raw=cctvCall("/api/state",session=session).data.optJSONArray("cameras")
        ?: throw CctvFailure("REGISTRY_FORMAT")
    val result=mutableListOf<CameraEntry>()
    for(i in 0 until raw.length()) {
        val item=raw.optJSONObject(i) ?: continue
        val id=item.optString("id")
        if(cameraHex.matches(id) && item.optBoolean("enabled")) {
            result.add(CameraEntry(id,item.optString("name","CCTV"),item.optString("site")))
        }
    }
    return result.distinctBy { it.id }.sortedBy { it.name.lowercase() }
}

private fun diagnostic(e: Exception): String = when(e) {
    is CctvFailure -> e.code
    is javax.net.ssl.SSLException -> "TLS_GAGAL"
    is java.net.SocketTimeoutException -> "TIMEOUT"
    is java.net.UnknownHostException -> "DNS_GAGAL"
    is java.io.IOException -> "JARINGAN_GAGAL"
    else -> "RESPONS_TIDAK_VALID"
}

@Composable
internal fun PbsCameraDiscovery(selectedId: String, onSelect: (String)->Unit) {
    var username by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var search by remember { mutableStateOf("") }
    var session by remember { mutableStateOf<ViewerSession?>(null) }
    var cameras by remember { mutableStateOf<List<CameraEntry>>(emptyList()) }
    var busy by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf("Belum login Manager") }
    val scope=rememberCoroutineScope()

    Text("Server: $CCTV_BASE", style=MaterialTheme.typography.bodySmall)
    Text("Akun ini hanya untuk PBS CCTV HLS/discovery. Kredensial Yoosee P2P dimasukkan terpisah pada mode P2P.",style=MaterialTheme.typography.bodySmall)
    if(session==null) {
        OutlinedTextField(username,{username=it},label={Text("Username viewer PBS CCTV (HLS)")},singleLine=true,enabled=!busy)
        OutlinedTextField(password,{password=it},label={Text("Password viewer PBS CCTV (HLS)")},singleLine=true,enabled=!busy,visualTransformation=PasswordVisualTransformation())
        Button(enabled=!busy && username.isNotBlank() && password.isNotEmpty(),onClick={
            val u=username.trim()
            val p=password
            password=""
            busy=true
            message="Menghubungi /api/login..."
            scope.launch {
                var stage="LOGIN"
                try {
                    val reply=withContext(Dispatchers.IO) {
                        cctvCall("/api/login",JSONObject().put("username",u).put("password",p))
                    }
                    val csrf=reply.data.optString("csrf")
                    if(reply.cookie.isEmpty()) throw CctvFailure("COOKIE_TIDAK_VALID")
                    if(!cameraHex.matches(csrf)) throw CctvFailure("CSRF_TIDAK_VALID")
                    val s=ViewerSession(reply.cookie,csrf)
                    session=s
                    stage="REGISTRY"
                    message="Login berhasil; mengambil kamera..."
                    cameras=withContext(Dispatchers.IO){registry(s)}
                    message="Login berhasil • kamera aktif: "+cameras.size
                } catch(e:kotlinx.coroutines.CancellationException) { throw e }
                catch(e:Exception) {
                    cameras=emptyList()
                    if(stage=="LOGIN" || (e is CctvFailure && e.code=="HTTP 401")) session=null
                    message=stage+": "+diagnostic(e)
                } finally {busy=false}
            }
        }) {Text("Login & Ambil Daftar Kamera")}
    } else {
        Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            Button(enabled=!busy,onClick={
                val s=session ?: return@Button
                busy=true
                scope.launch {
                    try {
                        cameras=withContext(Dispatchers.IO){registry(s)}
                        message="Registry berhasil • kamera aktif: "+cameras.size
                    } catch(e:kotlinx.coroutines.CancellationException) { throw e }
                    catch(e:Exception){
                        cameras=emptyList()
                        if(e is CctvFailure && e.code=="HTTP 401")session=null
                        message="REGISTRY: "+diagnostic(e)
                    } finally {busy=false}
                }
            }) {Text("Refresh kamera")}
            OutlinedButton(enabled=!busy,onClick={
                val s=session ?: return@OutlinedButton
                session=null
                cameras=emptyList()
                busy=true
                scope.launch {
                    try {
                        withContext(Dispatchers.IO){cctvCall("/api/logout",JSONObject(),s)}
                        message="Logout Manager berhasil"
                    } catch(e:kotlinx.coroutines.CancellationException) { throw e }
                    catch(e:Exception){message="Sesi lokal dihapus; logout server: "+diagnostic(e)}
                    finally {busy=false}
                }
            }) {Text("Logout")}
        }
        OutlinedTextField(search,{search=it},label={Text("Cari nama atau lokasi kamera")},singleLine=true)
        val matches=cameras.filter{it.name.contains(search,true)||it.site.contains(search,true)}
        matches.take(60).forEach{cam->
            FilterChip(selected=selectedId==cam.id,onClick={onSelect(cam.id)},label={Text(cam.name+" • "+cam.site)})
        }
        if(matches.size>60) Text("Persempit pencarian untuk kamera lain.",style=MaterialTheme.typography.bodySmall)
    }
    Text(message,style=MaterialTheme.typography.bodySmall)
    if(selectedId.isNotBlank()) {
        Text("Pilihan: "+(cameras.firstOrNull{it.id==selectedId}?.name ?: "Kamera tersimpan"),style=MaterialTheme.typography.bodySmall)
        TextButton(onClick={onSelect("")}){Text("Hapus pilihan Manager (pertahankan TV)")}
    }
    Text("Sesi Manager tidak ditransfer ke TV. Login TV masih diperlukan. Password tidak disimpan.",style=MaterialTheme.typography.bodySmall)
}
