from pathlib import Path
F=Path('feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher')
A=Path('app/src/main/kotlin/tv/cleanyour/app')
def edit(p,old,new):
    s=p.read_text();n=s.count(old)
    if n!=1:raise RuntimeError(f'{p}: expected one anchor, got {n}: {old[:150]}')
    p.write_text(s.replace(old,new,1))
p=F/'PbsTvSettings.kt'
anchor='    val showNetflix: Boolean = true,'
edit(p,anchor,anchor+'''
    val showCctv: Boolean = false,
    val cctvMode: String = "hls",
    val cctvCameraId: String = "",
    val cctvQuality: String = "sd",
    val cctvAutoPreview: Boolean = false,
    val cctvReconnect: Boolean = true,''')
p=A/'PbsTvSettingsVault.kt'
anchor='            showNetflix = p.getBoolean("show_netflix", true),'
edit(p,anchor,anchor+'''
            showCctv = p.getBoolean("show_cctv", false),
            cctvMode = p.getString("cctv_mode", "hls") ?: "hls",
            cctvCameraId = p.getString("cctv_camera_id", "") ?: "",
            cctvQuality = p.getString("cctv_quality", "sd") ?: "sd",
            cctvAutoPreview = p.getBoolean("cctv_auto_preview", false),
            cctvReconnect = p.getBoolean("cctv_reconnect", true),''')
anchor='            .putBoolean("show_netflix", value.showNetflix)'
edit(p,anchor,anchor+'''
            .putBoolean("show_cctv", value.showCctv)
            .putString("cctv_mode", value.cctvMode)
            .putString("cctv_camera_id", value.cctvCameraId)
            .putString("cctv_quality", value.cctvQuality)
            .putBoolean("cctv_auto_preview", value.cctvAutoPreview)
            .putBoolean("cctv_reconnect", value.cctvReconnect)''')
p=F/'PbsTvSettingsSheet.kt'
anchor='''                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan Netflix Top 10 Indonesia", Modifier.weight(1f))
                        Switch(draft.showNetflix, { draft = draft.copy(showNetflix = it) })
                    }'''
edit(p,anchor,anchor+'''
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan widget CCTV", Modifier.weight(1f))
                        Switch(draft.showCctv, { draft = draft.copy(showCctv = it) })
                    }
                    if (draft.showCctv) {
                        Text("Server: https://cctv.pbsgroup.id", style = MaterialTheme.typography.bodySmall)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            FilterChip(draft.cctvMode == "hls", { draft = draft.copy(cctvMode = "hls") }, label = { Text("HLS") })
                            FilterChip(draft.cctvMode == "p2p", { draft = draft.copy(cctvMode = "p2p") }, label = { Text("P2P") })
                            FilterChip(draft.cctvMode == "auto", { draft = draft.copy(cctvMode = "auto") }, label = { Text("Auto") })
                        }
                        Text("P2P Android belum terverifikasi. Auto memakai HLS. Login viewer dan daftar kamera tersedia di TV.", style = MaterialTheme.typography.bodySmall)
                        androidx.compose.material3.OutlinedTextField(value = draft.cctvCameraId, onValueChange = { draft = draft.copy(cctvCameraId = it.trim()) }, label = { Text("PBS Camera ID (64 hex, opsional)") }, singleLine = true)
                        Text("Kosongkan untuk mempertahankan kamera yang dipilih di TV.", style = MaterialTheme.typography.bodySmall)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            FilterChip(draft.cctvQuality == "sd", { draft = draft.copy(cctvQuality = "sd") }, label = { Text("SD") })
                            FilterChip(draft.cctvQuality == "hd", { draft = draft.copy(cctvQuality = "hd") }, label = { Text("HD") })
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("Auto preview (mengikuti izin server)", Modifier.weight(1f))
                            Switch(draft.cctvAutoPreview, { draft = draft.copy(cctvAutoPreview = it) })
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("Auto reconnect", Modifier.weight(1f))
                            Switch(draft.cctvReconnect, { draft = draft.copy(cctvReconnect = it) })
                        }
                    }''')
p=A/'AppRoot.kt'
anchor='        .put("show_netflix",settings.showNetflix)'
edit(p,anchor,anchor+'''
        .put("show_cctv",settings.showCctv)
        .put("cctv_mode",settings.cctvMode)
        .apply { if (settings.cctvCameraId.isNotBlank()) put("cctv_camera_id",settings.cctvCameraId) }
        .put("cctv_quality",settings.cctvQuality)
        .put("cctv_auto_preview",settings.cctvAutoPreview)
        .put("cctv_reconnect",settings.cctvReconnect)''')
anchor='                        "show_netflix" to settings.showNetflix.toString(),'
edit(p,anchor,anchor+'''
                        "show_cctv" to settings.showCctv.toString(),
                        "cctv_mode" to settings.cctvMode,
                        "cctv_quality" to settings.cctvQuality,
                        "cctv_auto_preview" to settings.cctvAutoPreview.toString(),
                        "cctv_reconnect" to settings.cctvReconnect.toString(),''')
# Conditional camera ID is not compared in existing Manager read-back map when blank.
anchor='    require(settings.calendarDisplayMode == "simple" || settings.calendarDisplayMode == "detail") {'
edit(p,anchor,'''    require(settings.cctvMode in listOf("hls", "p2p", "auto")) { "Mode CCTV tidak valid." }
    require(settings.cctvQuality in listOf("sd", "hd")) { "Kualitas CCTV tidak valid." }
    require(settings.cctvCameraId.isBlank() || settings.cctvCameraId.matches(Regex("[a-f0-9]{64}"))) { "Camera ID PBS tidak valid." }
'''+anchor)
p=Path('app/build.gradle.kts')
edit(p,'versionCode = 66','versionCode = 67')
edit(p,'versionName = "1.0.36"','versionName = "1.0.37"')
print('PBS Manager v137 non-secret CCTV settings applied.')
