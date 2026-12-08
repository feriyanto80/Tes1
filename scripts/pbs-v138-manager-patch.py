from pathlib import Path

F=Path('feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher')
A=Path('app/src/main/kotlin/tv/cleanyour/app')
def edit(p,old,new):
    s=p.read_text()
    assert s.count(old)==1, (str(p),old[:100],s.count(old))
    p.write_text(s.replace(old,new,1))

p=F/'PbsTvSettingsSheet.kt'
edit(p,'''                        Text("P2P Android belum terverifikasi. Auto memakai HLS. Login viewer dan daftar kamera tersedia di TV.", style = MaterialTheme.typography.bodySmall)
                        androidx.compose.material3.OutlinedTextField(value = draft.cctvCameraId, onValueChange = { draft = draft.copy(cctvCameraId = it.trim()) }, label = { Text("PBS Camera ID (64 hex, opsional)") }, singleLine = true)
                        Text("Kosongkan untuk mempertahankan kamera yang dipilih di TV.", style = MaterialTheme.typography.bodySmall)''','''                        Text("CCTV Control Center", style = MaterialTheme.typography.titleMedium)
                        PbsCameraDiscovery(draft.cctvCameraId) { draft = draft.copy(cctvCameraId = it) }
                        Text("P2P belum operasional. Auto memakai HLS. Pilihan kamera disinkronkan; sesi TV tetap terpisah sampai backend mendukung pairing.", style = MaterialTheme.typography.bodySmall)''')
p=F/'PbsCameraDiscovery.kt'
assert not p.exists()
p.write_text(Path(__file__).resolve().parent.parent.joinpath('payload/PbsCameraDiscovery.kt').read_text())
p=A/'AppRoot.kt'
edit(p,'''                        "cctv_reconnect" to settings.cctvReconnect.toString(),''','''                        "cctv_reconnect" to settings.cctvReconnect.toString(),''')
# The existing sync read-back map is unchanged, because its handling of conditional keys
# has not been verified against the upstream generated source.
p=Path('app/build.gradle.kts')
edit(p,'versionCode = 67','versionCode = 68')
edit(p,'versionName = "1.0.37"','versionName = "1.0.38"')
print('PBS v138 Manager camera discovery preview; local viewer only; SSO pairing gated.')
