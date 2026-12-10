from pathlib import Path
import re

F = Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")

def edit(path, old, new, label):
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

# 1) The selected transport owns the only visible credential/discovery panel.
p = F / "PbsTvSettingsSheet.kt"
edit(p,
'''                        Text("CCTV Control Center", style = MaterialTheme.typography.titleMedium)''',
'''                        if (draft.cctvMode != "p2p") {
                            Text("CCTV Control Center", style = MaterialTheme.typography.titleMedium)
                            if (draft.cctvMode == "auto") {
                                Text("Mode Auto saat ini memakai HLS sebagai fallback sampai Native P2P lolos verifikasi.",
                                    style = MaterialTheme.typography.bodySmall)
                            }
                        }''',
"show HLS heading only for HLS/Auto")

old_call = '''                        PbsCameraDiscovery(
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
                        )'''
new_call = '''                        if (draft.cctvMode == "p2p") {
                            PbsCameraDiscovery(
                                selectedId = draft.cctvCameraId,
                                onSelect = { draft = draft.copy(cctvCameraId = it) },
                                p2pMode = true,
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
                            )
                        } else {
                            PbsCameraDiscovery(
                                selectedId = draft.cctvCameraId,
                                onSelect = { draft = draft.copy(cctvCameraId = it) },
                            )
                        }'''
edit(p, old_call, new_call, "render only the selected CCTV authentication mode")

# 2) PbsCameraDiscovery keeps the PBS session restore alive, but hides all HLS
# fields, registry chips, and HLS session controls while P2P is selected.
p = F / "PbsCameraDiscovery.kt"
s = p.read_text()
hls_start = '    Text("Server: $CCTV_BASE", style=MaterialTheme.typography.bodySmall)'
p2p_start = '    if (p2pMode) {\n        Spacer(Modifier.height(12.dp))'
if s.count(hls_start) != 1 or s.count(p2p_start) != 1:
    raise RuntimeError("HLS/P2P section anchors are not unique")
a = s.index(hls_start)
b = s.index(p2p_start, a)
s = s[:a] + '    if (!p2pMode) {\n' + s[a:b] + '    }\n\n' + s[b:]

# The HLS-only status, camera chips, and viewer logout must also disappear in P2P mode.
tail_start = '    Text(message,style=MaterialTheme.typography.bodySmall)'
tail_end = '    Text("Login Manager menyimpan user/password dalam Android Keystore AES-GCM. Tekan Sinkronisasi untuk mengirim melalui koneksi ADB tepercaya; TV mengenkripsi ulang di Android Keystore. Tidak ada kode pairing.",style=MaterialTheme.typography.bodySmall)'
if s.count(tail_start) != 1 or s.count(tail_end) != 1:
    raise RuntimeError("HLS status tail anchors are not unique")
a = s.index(tail_start)
b = s.index(tail_end, a) + len(tail_end)
s = s[:a] + '    if (!p2pMode) {\n' + s[a:b] + '\n    }' + s[b:]
p.write_text(s)

# A missing PBS session is not an administrator requirement. The PBS viewer
# session is restored silently from Manager's encrypted vault when available.
edit(p,
'''            if (session == null) "Login akun viewer PBS CCTV terlebih dahulu untuk membuka sesi HTTPS yang aman."''',
'''            if (session == null) "Sesi PBS CCTV belum aktif. Aktifkan sekali melalui mode HLS; setelah tersimpan, sesi dipulihkan otomatis saat memilih P2P."''',
"explain PBS session dependency without showing HLS form")

# Put the primary P2P login button directly below the account inputs and give
# every action full width; this avoids the narrow vertical Refresh button.
edit(p,
'''        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(enabled = !p2pBusy && session != null && p2pUsername.isNotBlank(),''',
'''        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(modifier = Modifier.fillMaxWidth(), enabled = !p2pBusy && session != null && p2pUsername.isNotBlank(),''',
"stack P2P actions and make Login full width")
edit(p,
'''            OutlinedButton(enabled = !p2pBusy && session != null,
                onClick = {
                    val active = session ?: return@OutlinedButton
                    p2pBusy = true
                    p2pMessage = "Memuat daftar kamera Yoosee..."''',
'''            OutlinedButton(modifier = Modifier.fillMaxWidth(), enabled = !p2pBusy && session != null,
                onClick = {
                    val active = session ?: return@OutlinedButton
                    p2pBusy = true
                    p2pMessage = "Memuat daftar kamera Yoosee..."''',
"full width camera list button")
edit(p,
'''            OutlinedButton(enabled = !p2pBusy && session != null && p2pEmail.isNotBlank(),
                onClick = {
                    val active = session ?: return@OutlinedButton
                    p2pBusy = true
                    p2pMessage = "Memperbarui daftar kamera Yoosee..."''',
'''            OutlinedButton(modifier = Modifier.fillMaxWidth(), enabled = !p2pBusy && session != null && p2pEmail.isNotBlank(),
                onClick = {
                    val active = session ?: return@OutlinedButton
                    p2pBusy = true
                    p2pMessage = "Memperbarui daftar kamera Yoosee..."''',
"full width refresh button")

# 3) Identify stale backend deployment explicitly. The P2P endpoints in
# backend v0.0.20.6 are placed before the global admin-only route guard.
# A 403 'Administrator required' therefore means this route did not match
# the running server (usually v0.0.20.5/older), not that this viewer needs admin.
p = F / "PbsYooseeP2pApi.kt"
edit(p,
'''            if (status != 200 && !(allowConflict && status == 409)) {
                val code = json.optString("code").ifBlank { "HTTP_$status" }
                val message = json.optString("message").ifBlank {
                    json.optString("error").ifBlank { "Permintaan P2P gagal (HTTP $status)." }
                }
                throw PbsP2pApiException(code, message)
            }''',
'''            if (status != 200 && !(allowConflict && status == 409)) {
                val message = json.optString("message").ifBlank {
                    json.optString("error").ifBlank { "Permintaan P2P gagal (HTTP $status)." }
                }
                if (status == 403 && message.equals("Administrator required", ignoreCase = true)) {
                    throw PbsP2pApiException(
                        "P2P_ENDPOINT_NOT_DEPLOYED",
                        "Server aktif belum mengenali endpoint P2P v0.0.20.6. Periksa /pbs-ready; jangan ubah role akun menjadi administrator."
                    )
                }
                val code = json.optString("code").ifBlank { "HTTP_$status" }
                throw PbsP2pApiException(code, message)
            }''',
"translate unmatched route admin guard into backend deployment diagnostic")

# Probe the public runtime marker before attempting Yoosee authentication.
probe = '''    private fun requireP2pRuntime() {
        val connection = URL("$BASE/pbs-ready").openConnection() as HttpsURLConnection
        connection.instanceFollowRedirects = false
        connection.connectTimeout = 8000
        connection.readTimeout = 8000
        connection.useCaches = false
        connection.setRequestProperty("Accept", "application/json")
        try {
            val status = connection.responseCode
            if (status != 200) throw PbsP2pApiException(
                "P2P_BACKEND_VERSION_UNAVAILABLE",
                "Tidak dapat memverifikasi runtime PBS CCTV. Pastikan backend v0.0.20.6 sudah terpasang."
            )
            val json = JSONObject(connection.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() })
            val version = json.optString("version")
            val parts = version.split(".").map { it.toIntOrNull() ?: 0 }
            val required = listOf(0, 0, 20, 6)
            val newer = (0 until maxOf(parts.size, required.size)).firstNotNullOfOrNull { i ->
                val actual = parts.getOrElse(i) { 0 }
                val minimum = required.getOrElse(i) { 0 }
                if (actual == minimum) null else actual > minimum
            } ?: false
            val equal = (0 until maxOf(parts.size, required.size)).all {
                parts.getOrElse(it) { 0 } == required.getOrElse(it) { 0 }
            }
            if (!newer && !equal) throw PbsP2pApiException(
                "P2P_BACKEND_UPDATE_REQUIRED",
                "Runtime PBS CCTV saat ini $version; diperlukan minimal 0.0.20.6 untuk login Yoosee P2P."
            )
        } catch (e: PbsP2pApiException) {
            throw e
        } catch (e: Exception) {
            throw PbsP2pApiException(
                "P2P_BACKEND_VERSION_UNAVAILABLE",
                "Pemeriksaan runtime PBS CCTV gagal. Pastikan backend v0.0.20.6 sudah terpasang."
            )
        } finally {
            connection.disconnect()
        }
    }

'''
anchor = '''    fun login(session: ViewerSession, email: String, region: String, password: String): PbsP2pSnapshot {
        val reply = call("/api/tv/p2p/login",'''
if p.read_text().count(anchor) != 1:
    raise RuntimeError("P2P runtime probe insertion anchor mismatch")
p.write_text(p.read_text().replace(anchor, probe + anchor.replace(
    '        val reply = call("/api/tv/p2p/login",',
    '        requireP2pRuntime()\n        val reply = call("/api/tv/p2p/login",'
), 1))

# 4) Advance Manager version only; embedded Launcher identity/version remains pinned.
version = Path("app/build.gradle.kts")
vs = version.read_text()
if vs.count("versionCode = 76") != 1 or vs.count('versionName = "1.0.46"') != 1:
    raise RuntimeError("Manager v1.0.46 baseline mismatch")
version.write_text(vs.replace("versionCode = 76", "versionCode = 77", 1)
                   .replace('versionName = "1.0.46"', 'versionName = "1.0.47"', 1))

# Static regression gates.
sheet = (F / "PbsTvSettingsSheet.kt").read_text()
discovery = (F / "PbsCameraDiscovery.kt").read_text()
api = (F / "PbsYooseeP2pApi.kt").read_text()
print("DEBUG P2P visibility tokens:", discovery.count("p2pMode"), discovery.count("if (!p2pMode)"), discovery.count("if (p2pMode)"))
checks = {
    "P2P selection renders P2P-only discovery branch": 'if (draft.cctvMode == "p2p") {' in sheet and 'p2pMode = true' in sheet,
    "HLS/Auto selection renders HLS discovery branch": 'PbsCameraDiscovery(\n                                selectedId = draft.cctvCameraId,\n                                onSelect = { draft = draft.copy(cctvCameraId = it) },' in sheet and '} else {' in sheet,
    "HLS controls are hidden in P2P mode": 'if (!p2pMode) {' in discovery and 'if (p2pMode) {' in discovery,
    "P2P actions are stacked full-width": 'Column(verticalArrangement = Arrangement.spacedBy(8.dp))' in discovery and discovery.count('modifier = Modifier.fillMaxWidth(), enabled = !p2pBusy') >= 3,
    "P2P runtime is checked before login": "requireP2pRuntime()" in api and '"$BASE/pbs-ready"' in api,
    "Administrator required is mapped to backend deployment mismatch": "P2P_ENDPOINT_NOT_DEPLOYED" in api and "jangan ubah role akun menjadi administrator" in api,
    "Manager version 1.0.47/code 77": "versionCode = 77" in version.read_text() and 'versionName = "1.0.47"' in version.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.47 UI/auth regression checks failed")
print("PBS CleanYourTV Manager v1.0.47: exclusive HLS/P2P UI, full-width actions, backend runtime preflight.")
