from pathlib import Path

F = Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
A = Path("app/src/main/kotlin/tv/cleanyour/app")

def edit(path, old, new, label):
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

api = r'''package tv.cleanyour.feature.launcher

import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.net.URL
import javax.net.ssl.HttpsURLConnection

internal data class PbsP2pCamera(
    val deviceId: String,
    val name: String,
    val nativeReady: Boolean,
    val nativeStatus: String,
    val nativeMessage: String
)

internal data class PbsP2pSnapshot(
    val email: String,
    val region: String,
    val cameras: List<PbsP2pCamera>
)

internal data class PbsP2pCheck(val code: String, val message: String, val nativeReady: Boolean)

internal class PbsP2pApiException(val code: String, message: String) : Exception(message)

internal object PbsYooseeP2pApi {
    private const val BASE = "https://cctv.pbsgroup.id"
    private val idPattern = Regex("[0-9]{1,32}")

    private data class Reply(val status: Int, val json: JSONObject)

    private fun call(path: String, body: JSONObject?, session: ViewerSession, allowConflict: Boolean = false): Reply {
        require(path in setOf(
            "/api/tv/p2p/login", "/api/tv/p2p/cameras", "/api/tv/p2p/refresh",
            "/api/tv/p2p/logout", "/api/tv/p2p/test"
        )) { "Endpoint P2P tidak diizinkan." }
        val connection = URL(BASE + path).openConnection() as HttpsURLConnection
        connection.instanceFollowRedirects = false
        connection.connectTimeout = 10000
        connection.readTimeout = 120000
        connection.useCaches = false
        connection.setRequestProperty("Accept", "application/json")
        connection.setRequestProperty("Cookie", session.cookie)
        if (body != null) {
            connection.requestMethod = "POST"
            connection.doOutput = true
            connection.setRequestProperty("Content-Type", "application/json")
            connection.setRequestProperty("x-csrf-token", session.csrf)
            val bytes = body.toString().toByteArray(Charsets.UTF_8)
            connection.setFixedLengthStreamingMode(bytes.size)
            connection.outputStream.use { it.write(bytes) }
        }
        try {
            val status = connection.responseCode
            val stream = (if (status in 200..299) connection.inputStream else connection.errorStream)
                ?: throw PbsP2pApiException("HTTP_$status", "Backend CCTV tidak memberikan respons.")
            val output = ByteArrayOutputStream()
            stream.use { input ->
                val buffer = ByteArray(8192)
                while (true) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    if (output.size() + count > 4 * 1024 * 1024)
                        throw PbsP2pApiException("RESPONSE_TOO_LARGE", "Respons P2P terlalu besar.")
                    output.write(buffer, 0, count)
                }
            }
            val json = try { JSONObject(output.toString("UTF-8")) }
                catch (_: Exception) { throw PbsP2pApiException("INVALID_JSON", "Respons P2P bukan JSON valid.") }
            if (status != 200 && !(allowConflict && status == 409)) {
                val code = json.optString("code").ifBlank { "HTTP_$status" }
                val message = json.optString("message").ifBlank {
                    json.optString("error").ifBlank { "Permintaan P2P gagal (HTTP $status)." }
                }
                throw PbsP2pApiException(code, message)
            }
            return Reply(status, json)
        } finally {
            connection.disconnect()
        }
    }

    private fun cameras(json: JSONObject): List<PbsP2pCamera> {
        val raw = json.optJSONArray("cameras") ?: JSONArray()
        if (raw.length() > 5000) throw PbsP2pApiException("CAMERA_LIST_TOO_LARGE", "Daftar kamera melebihi batas.")
        val seen = HashSet<String>()
        val result = ArrayList<PbsP2pCamera>()
        for (index in 0 until raw.length()) {
            val item = raw.optJSONObject(index) ?: continue
            val id = item.optString("device_id")
            if (!idPattern.matches(id) || !seen.add(id)) continue
            result.add(PbsP2pCamera(
                deviceId = id,
                name = item.optString("name", "Yoosee Camera").take(255),
                nativeReady = item.optBoolean("native_ready", false),
                nativeStatus = item.optString("native_status", item.optString("code", "UNRESOLVED")),
                nativeMessage = item.optString("native_message", item.optString("message", "Native P2P belum terverifikasi."))
            ))
        }
        return result.sortedBy { it.name.lowercase() }
    }

    private fun snapshot(json: JSONObject, fallbackEmail: String = "", fallbackRegion: String = "ID"): PbsP2pSnapshot {
        val account = json.optJSONObject("account")
        return PbsP2pSnapshot(
            email = account?.optString("email").orEmpty().ifBlank { fallbackEmail },
            region = account?.optString("region").orEmpty().ifBlank { fallbackRegion },
            cameras = cameras(json)
        )
    }

    fun login(session: ViewerSession, email: String, region: String, password: String): PbsP2pSnapshot {
        val reply = call("/api/tv/p2p/login",
            JSONObject().put("email", email.trim()).put("region", region.trim().uppercase()).put("password", password),
            session)
        if (!reply.json.optBoolean("ok")) throw PbsP2pApiException(
            reply.json.optString("code", "LOGIN_FAILED"),
            reply.json.optString("message", "Login Yoosee gagal.")
        )
        return snapshot(reply.json, email.trim(), region.trim().uppercase())
    }

    fun cameras(session: ViewerSession): PbsP2pSnapshot =
        snapshot(call("/api/tv/p2p/cameras", null, session).json)

    fun refresh(session: ViewerSession): PbsP2pSnapshot =
        snapshot(call("/api/tv/p2p/refresh", JSONObject(), session).json)

    fun logout(session: ViewerSession) {
        call("/api/tv/p2p/logout", JSONObject(), session)
    }

    fun test(session: ViewerSession, deviceId: String): PbsP2pCheck {
        val reply = call("/api/tv/p2p/test", JSONObject().put("device_id", deviceId), session, allowConflict = true)
        return PbsP2pCheck(
            code = reply.json.optString("code", if (reply.status == 409) "NATIVE_P2P_BLOCKED" else "UNKNOWN"),
            message = reply.json.optString("message", "Native Live belum tersedia."),
            nativeReady = reply.json.optBoolean("native_ready", false)
        )
    }
}
'''
api_path = F / "PbsYooseeP2pApi.kt"
if api_path.exists():
    raise RuntimeError("PbsYooseeP2pApi.kt already exists")
api_path.write_text(api)

p = F / "PbsCameraDiscovery.kt"
edit(p, "private data class ViewerSession(val cookie: String, val csrf: String)",
     "internal data class ViewerSession(val cookie: String, val csrf: String)",
     "expose session type to P2P API")
edit(p,
'''internal fun PbsCameraDiscovery(selectedId: String, onSelect: (String)->Unit) {''',
'''internal fun PbsCameraDiscovery(
    selectedId: String,
    onSelect: (String)->Unit,
    p2pMode: Boolean = false,
    p2pUsername: String = "",
    p2pPassword: String = "",
    p2pRegion: String = "ID",
    onP2pPasswordConsumed: () -> Unit = {},
    onP2pCredentialsSaved: (String) -> Unit = {},
    onP2pCredentialsCleared: () -> Unit = {},
) {''',
"Manager discovery receives P2P account fields")
edit(p,
'''    var message by remember { mutableStateOf("Belum login Manager") }
    var credentialSaved by remember(context) { mutableStateOf(PbsCctvCredentialsVault.hasCredentials(context)) }
    val scope=rememberCoroutineScope()''',
'''    var message by remember { mutableStateOf("Belum login Manager") }
    var credentialSaved by remember(context) { mutableStateOf(PbsCctvCredentialsVault.hasCredentials(context)) }
    var p2pCameras by remember { mutableStateOf<List<PbsP2pCamera>>(emptyList()) }
    var p2pEmail by remember { mutableStateOf("") }
    var p2pBusy by remember { mutableStateOf(false) }
    var p2pMessage by remember { mutableStateOf("Belum login akun Yoosee P2P") }
    val scope=rememberCoroutineScope()''',
"Manager P2P camera state")

panel = r'''    if (p2pMode) {
        Spacer(Modifier.height(12.dp))
        Text("YOOSEe P2P ACCOUNT & CAMERA DISCOVERY", style = MaterialTheme.typography.titleSmall)
        Text(
            if (session == null) "Login akun viewer PBS CCTV terlebih dahulu untuk membuka sesi HTTPS yang aman."
            else "Sesi PBS aktif. Login Yoosee diproses oleh backend PBS dan password disimpan terenkripsi di server.",
            style = MaterialTheme.typography.bodySmall
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(enabled = !p2pBusy && session != null && p2pUsername.isNotBlank(),
                onClick = {
                    val active = session ?: return@Button
                    val saved = runCatching { YooseeP2pCredentialsVault.read(context) }.getOrNull()
                    val user = p2pUsername.trim().ifBlank { saved?.first.orEmpty() }
                    val pass = p2pPassword.ifEmpty { saved?.second.orEmpty() }
                    if (user.isBlank() || pass.isEmpty()) {
                        p2pMessage = "Masukkan password akun Yoosee terlebih dahulu."
                        return@Button
                    }
                    if (p2pRegion.trim().uppercase().length !in 2..8) {
                        p2pMessage = "Region Yoosee tidak valid. Gunakan ID untuk Indonesia."
                        return@Button
                    }
                    p2pBusy = true
                    p2pMessage = "Mengautentikasi akun Yoosee dan mengambil daftar kamera..."
                    scope.launch {
                        try {
                            val result = withContext(Dispatchers.IO) {
                                PbsYooseeP2pApi.login(active, user, p2pRegion, pass)
                            }
                            YooseeP2pCredentialsVault.save(context, user, pass)
                            p2pEmail = result.email
                            p2pCameras = result.cameras
                            onP2pCredentialsSaved(user)
                            onP2pPasswordConsumed()
                            p2pMessage = "Login Yoosee berhasil • kamera ditemukan: ${{result.cameras.size}"
                        } catch (e: kotlinx.coroutines.CancellationException) { throw e }
                        catch (e: Exception) {
                            p2pMessage = when (e) {
                                is PbsP2pApiException -> if (e.code == "HTTP_404")
                                    "Backend belum mendukung P2P. Pasang PBS CCTV v0.0.20.6 terlebih dahulu."
                                else "${{e.code}: ${{e.message ?: "Login/discovery gagal."}"
                                else -> "LOGIN YOOSEE: ${{e.javaClass.simpleName}"
                            }
                        } finally { p2pBusy = false }
                    }
                }) { Text("Login Yoosee") }
            OutlinedButton(enabled = !p2pBusy && session != null,
                onClick = {
                    val active = session ?: return@OutlinedButton
                    p2pBusy = true
                    p2pMessage = "Memuat daftar kamera Yoosee..."
                    scope.launch {
                        try {
                            val result = withContext(Dispatchers.IO) { PbsYooseeP2pApi.cameras(active) }
                            p2pEmail = result.email
                            p2pCameras = result.cameras
                            p2pMessage = if (result.email.isBlank()) "Belum ada akun Yoosee yang terhubung."
                                else "Daftar kamera dimuat • ${{result.cameras.size} kamera"
                        } catch (e: kotlinx.coroutines.CancellationException) { throw e }
                        catch (e: Exception) {
                            p2pMessage = if (e is PbsP2pApiException && e.code == "HTTP_404")
                                "Backend belum mendukung P2P. Pasang PBS CCTV v0.0.20.6 terlebih dahulu."
                            else "CAMERA LIST: ${{e.message ?: e.javaClass.simpleName}"
                        } finally { p2pBusy = false }
                    }
                }) { Text("Muat Kamera") }
            OutlinedButton(enabled = !p2pBusy && session != null && p2pEmail.isNotBlank(),
                onClick = {
                    val active = session ?: return@OutlinedButton
                    p2pBusy = true
                    p2pMessage = "Memperbarui daftar kamera Yoosee..."
                    scope.launch {
                        try {
                            val result = withContext(Dispatchers.IO) { PbsYooseeP2pApi.refresh(active) }
                            p2pCameras = result.cameras
                            p2pMessage = "Refresh berhasil • ${{result.cameras.size} kamera"
                        } catch (e: kotlinx.coroutines.CancellationException) { throw e }
                        catch (e: Exception) { p2pMessage = "REFRESH: ${{e.message ?: e.javaClass.simpleName}" }
                        finally { p2pBusy = false }
                    }
                }) { Text("Refresh") }
        }
        if (p2pEmail.isNotBlank()) {
            Text("Yoosee: $p2pEmail", style = MaterialTheme.typography.bodySmall)
            TextButton(enabled = !p2pBusy && session != null, onClick = {
                val active = session ?: return@TextButton
                p2pBusy = true
                scope.launch {
                    try {
                        withContext(Dispatchers.IO) { PbsYooseeP2pApi.logout(active) }
                        YooseeP2pCredentialsVault.clear(context)
                        p2pEmail = ""
                        p2pCameras = emptyList()
                        p2pMessage = "Logout Yoosee berhasil. Sesi viewer HLS tetap aktif."
                        onP2pCredentialsCleared()
                    } catch (e: kotlinx.coroutines.CancellationException) { throw e }
                    catch (e: Exception) { p2pMessage = "LOGOUT P2P: ${{e.message ?: e.javaClass.simpleName}" }
                    finally { p2pBusy = false }
                }
            }) { Text("Logout Yoosee P2P") }
        }
        Text(p2pMessage, style = MaterialTheme.typography.bodySmall)
        p2pCameras.take(40).forEach { camera ->
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(camera.name, style = MaterialTheme.typography.titleSmall)
                    Text("Device ID: ${{camera.deviceId}", style = MaterialTheme.typography.bodySmall)
                    Text("Native P2P: ${{camera.nativeStatus}", style = MaterialTheme.typography.labelSmall)
                    Text(camera.nativeMessage, style = MaterialTheme.typography.bodySmall)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(enabled = false, onClick = {}) { Text("Test Live P2P (terkunci)") }
                        TextButton(enabled = !p2pBusy && session != null, onClick = {
                            val active = session ?: return@TextButton
                            p2pBusy = true
                            scope.launch {
                                try {
                                    val check = withContext(Dispatchers.IO) {
                                        PbsYooseeP2pApi.test(active, camera.deviceId)
                                    }
                                    p2pMessage = "${{camera.name}: ${{check.code} — ${{check.message}"
                                } catch (e: kotlinx.coroutines.CancellationException) { throw e }
                                catch (e: Exception) { p2pMessage = "P2P CHECK: ${{e.message ?: e.javaClass.simpleName}" }
                                finally { p2pBusy = false }
                            }
                        }) { Text("Periksa kesiapan Live") }
                    }
                }
            }
        }
        if (p2pCameras.size > 40)
            Text("Menampilkan 40 kamera pertama. Persempit pencarian jika diperlukan.", style = MaterialTheme.typography.bodySmall)
        if (p2pCameras.isNotEmpty())
            Text("Live preview Native P2P masih terkunci sampai SDK resmi, metadata sesi kamera, kompatibilitas perangkat, dan first-frame terverifikasi.",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
'''
anchor = '''    Text(message,style=MaterialTheme.typography.bodySmall)'''
if p.read_text().count(anchor) != 1:
    raise RuntimeError("P2P panel insertion anchor mismatch")
p.write_text(p.read_text().replace(anchor, panel + "\n" + anchor, 1))

p = F / "PbsTvSettingsSheet.kt"
edit(p,
'''    var p2pPassword by remember { mutableStateOf("") }
    var clearP2pCredentials by remember { mutableStateOf(false) }''',
'''    var p2pPassword by remember { mutableStateOf("") }
    var p2pRegion by remember { mutableStateOf("ID") }
    var p2pUsernameSavedState by remember(p2pUsernameSaved) { mutableStateOf(p2pUsernameSaved) }
    var p2pCredentialSaved by remember(p2pCredentialPresent) { mutableStateOf(p2pCredentialPresent) }
    var clearP2pCredentials by remember { mutableStateOf(false) }''',
"Yoosee region state")
edit(p,
'''                                value = p2pUsername,
                                onValueChange = { p2pUsername = it; clearP2pCredentials = false },''',
'''                                value = p2pUsername,
                                onValueChange = { p2pUsername = it; clearP2pCredentials = false; if (it.trim() != p2pUsernameSavedState) p2pCredentialSaved = false },''',
"reset saved P2P state when username changes")
edit(p,
'''                            OutlinedTextField(
                                value = p2pPassword,
                                onValueChange = { p2pPassword = it; clearP2pCredentials = false },
                                modifier = Modifier.fillMaxWidth(),
                                singleLine = true,
                                visualTransformation = PasswordVisualTransformation(),
                                label = { Text("Password akun Yoosee") },
                                supportingText = {
                                    Text(if (p2pCredentialPresent && !clearP2pCredentials)
                                        "Password sudah tersimpan; kosongkan untuk mempertahankan password saat ini."
                                        else "Masukkan password akun Yoosee. Password tidak ditampilkan kembali.")
                                },
                            )''',
'''                            OutlinedTextField(
                                value = p2pPassword,
                                onValueChange = { p2pPassword = it; clearP2pCredentials = false; if (it.isNotEmpty()) p2pCredentialSaved = false },
                                modifier = Modifier.fillMaxWidth(),
                                singleLine = true,
                                visualTransformation = PasswordVisualTransformation(),
                                label = { Text("Password akun Yoosee") },
                                supportingText = {
                                    Text(if (p2pCredentialSaved && !clearP2pCredentials)
                                        "Password sudah tersimpan di Manager; kosongkan untuk memakai password tersimpan."
                                        else "Masukkan password akun Yoosee. Password tidak ditampilkan kembali.")
                                },
                            )
                            OutlinedTextField(
                                value = p2pRegion,
                                onValueChange = { p2pRegion = it.filter { ch -> ch.isLetter() }.uppercase().take(8) },
                                modifier = Modifier.fillMaxWidth(),
                                singleLine = true,
                                label = { Text("Region akun Yoosee (ID untuk Indonesia)") },
                            )''',
"Yoosee region field")
edit(p,
'''                            if (p2pCredentialPresent && !clearP2pCredentials)
                                Text("Akun Yoosee tersimpan terenkripsi di Manager. Sinkronisasi akan mengenkripsi ulang di TV.",
                                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary)''',
'''                            if (p2pCredentialSaved && !clearP2pCredentials)
                                Text("Akun Yoosee tersimpan terenkripsi di Manager; login dan daftar kamera diproses melalui HTTPS.",
                                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary)''',
"correct saved P2P status text")
edit(p,
'''                            if (p2pPassword.isEmpty() &&
                                (!p2pCredentialPresent || p2pUser != p2pUsernameSaved)) {''',
'''                            if (p2pPassword.isEmpty() &&
                                (!p2pCredentialSaved || p2pUser != p2pUsernameSavedState)) {''',
"validate current saved P2P account")
edit(p,
'''                        val passwordToSave = p2pPassword
                        p2pPassword = ""''',
'''                        val passwordToSave = p2pPassword
                        if (passwordToSave.isNotEmpty()) {
                            p2pCredentialSaved = true
                            p2pUsernameSavedState = p2pUser
                        }
                        p2pPassword = ""''',
"update local saved state after settings save")

edit(p,
'''                            Text("Akun ini berbeda dari username/password viewer PBS CCTV untuk HLS. Kredensial dikirim hanya melalui sesi ADB Manager–TV, bukan ke server PBS.",''',
'''                            Text("Akun ini berbeda dari username/password viewer PBS CCTV untuk HLS. Login Yoosee dikirim melalui HTTPS ke cctv.pbsgroup.id; password disimpan terenkripsi di server dan tidak dikirim ke TV melalui ADB.",''',
"correct P2P credential transport explanation")
delete_block = '''                            if (p2pCredentialPresent && !clearP2pCredentials) {
                                TextButton(enabled = !busy, onClick = {
                                    p2pUsername = ""
                                    p2pPassword = ""
                                    clearP2pCredentials = true
                                    draft = draft.copy(cctvMode = "hls")
                                    status = "Akun Yoosee akan dihapus dari Manager dan TV saat Simpan & Sync."
                                }) { Text("Hapus akun Yoosee tersimpan") }
                            }
'''
edit(p, delete_block, "", "remove local-only P2P delete button")
edit(p,
'''                        PbsCameraDiscovery(draft.cctvCameraId) { draft = draft.copy(cctvCameraId = it) }''',
'''                        PbsCameraDiscovery(
                            selectedId = draft.cctvCameraId,
                            onSelect = { draft = draft.copy(cctvCameraId = it) },
                            p2pMode = draft.cctvMode == "p2p",
                            p2pUsername = p2pUsername,
                            p2pPassword = p2pPassword,
                            p2pRegion = p2pRegion,
                            onP2pPasswordConsumed = { p2pPassword = "" },
                            onP2pCredentialsSaved = { user ->
                                p2pUsername = user
                                p2pUsernameSavedState = user
                                p2pCredentialSaved = true
                                p2pPassword = ""
                                clearP2pCredentials = false
                            },
                            onP2pCredentialsCleared = {
                                p2pUsername = ""
                                p2pUsernameSavedState = ""
                                p2pCredentialSaved = false
                                p2pPassword = ""
                                clearP2pCredentials = false
                            },
                        )''',
"wire P2P account and camera panel")
edit(p,
'''                            "Pengaturan TV berhasil disinkronkan. Akun Yoosee P2P tersimpan terpisah dari login HLS."''',
'''                            "Pengaturan TV tersinkron. Kredensial Yoosee tetap di Manager; gunakan Login Yoosee untuk autentikasi dan discovery."''',
"clarify save is not Yoosee login")

p = A / "AppRoot.kt"
p2p_payload = '''    if (clearP2pCredentials) {
        require(settings.cctvMode != "p2p") { "Pilih HLS sebelum menghapus akun Yoosee P2P." }
        json.put("clear_p2p_credentials", true)
    } else if (settings.cctvMode == "p2p") {
        val (p2pUsername, p2pPassword) = p2pCredentials
            ?: throw IllegalArgumentException("Akun Yoosee P2P belum tersimpan di Manager.")
        require(p2pUsername.isNotBlank() && p2pUsername.length <= 120) { "Username Yoosee P2P tidak valid." }
        require(p2pPassword.isNotEmpty() && p2pPassword.length <= 256) { "Password Yoosee P2P tidak valid." }
        json.put("p2p_username", p2pUsername)
        json.put("p2p_password", p2pPassword)
    }
'''
edit(p,
'''                                    val p2pCredentials = if (value.cctvMode == "p2p")
                                        YooseeP2pCredentialsVault.read(context) else null
''',
"",
"do not decrypt Yoosee password for ADB sync")
edit(p, p2p_payload,
'''    // Yoosee P2P credentials stay in Manager and the authenticated HTTPS backend.
    // Never copy the Yoosee password into the Manager->TV ADB settings payload.
''',
"never send P2P credentials over ADB")
edit(p,
'''                                        PbsCctvCredentialsVault.read(context), p2pCredentials, clearP2p)''',
'''                                        PbsCctvCredentialsVault.read(context))''',
"remove P2P credentials from Manager-to-TV sync call")
edit(p,
'''                                        PbsCctvCredentialsVault.read(context),
                                        if (updated.cctvMode == "p2p") YooseeP2pCredentialsVault.read(context) else null)''',
'''                                        PbsCctvCredentialsVault.read(context))''',
"remove P2P credentials from Gemini settings sync")
edit(p,
'''    cctvCredentials: Pair<String, String>?,
    p2pCredentials: Pair<String, String>? = null,
    clearP2pCredentials: Boolean = false,
) {''',
'''    cctvCredentials: Pair<String, String>?,
) {''',
"remove P2P credentials from sync function signature")

p = Path("app/build.gradle.kts")
s = p.read_text()
if s.count("versionCode = 75") != 1 or s.count('versionName = "1.0.45"') != 1:
    raise RuntimeError("Manager v1.0.45 baseline mismatch")
p.write_text(s.replace("versionCode = 75", "versionCode = 76", 1)
              .replace('versionName = "1.0.45"', 'versionName = "1.0.46"', 1))

discovery = (F / "PbsCameraDiscovery.kt").read_text()
sheet = (F / "PbsTvSettingsSheet.kt").read_text()
app_root = (A / "AppRoot.kt").read_text()
api_source = api_path.read_text()
checks = {
    "P2P HTTPS API includes login, camera list, refresh, logout and test": all(x in api_source for x in ["/api/tv/p2p/login", "/api/tv/p2p/cameras", "/api/tv/p2p/refresh", "/api/tv/p2p/logout", "/api/tv/p2p/test"]),
    "P2P form is separate from HLS viewer login": "Username / Email akun Yoosee" in sheet and "Username viewer PBS CCTV (HLS)" in discovery,
    "P2P login uses authenticated PBS viewer session": "PbsYooseeP2pApi.login(active" in discovery and "Cookie" in api_source and "x-csrf-token" in api_source,
    "P2P camera discovery is visible in Manager": "Muat Kamera" in discovery and "PbsP2pCamera" in discovery,
    "Native Live button is visible but fail-closed": "Test Live P2P (terkunci)" in discovery and "enabled = false" in discovery,
    "P2P logout is independent": "PbsYooseeP2pApi.logout(active)" in discovery and "YooseeP2pCredentialsVault.clear(context)" in discovery,
    "Yoosee password is not sent over ADB": '"p2p_username"' not in app_root and '"p2p_password"' not in app_root and "Never copy the Yoosee password" in app_root,
    "HLS credentials remain on their original payload keys": '"cctv_username"' in app_root and '"cctv_password"' in app_root,
    "Manager version 1.0.46/code 76": "versionCode = 76" in p.read_text() and 'versionName = "1.0.46"' in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS v1.0.46 Manager P2P authentication/discovery checks failed")
print("PBS CleanYourTV Manager v1.0.46: Yoosee HTTPS authentication, user-scoped discovery, independent logout; Native Live remains gated.")
