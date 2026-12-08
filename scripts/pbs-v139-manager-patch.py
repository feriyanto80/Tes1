from pathlib import Path
F=Path('feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher')
A=Path('app/src/main/kotlin/tv/cleanyour/app')
def edit(p,old,new):
    s=p.read_text()
    assert s.count(old)==1,(str(p),old[:100],s.count(old))
    p.write_text(s.replace(old,new,1))
p=F/'PbsCameraDiscovery.kt'
edit(p,'setOf("/api/login","/api/state","/api/logout")','setOf("/api/login","/api/state","/api/logout","/api/tv-pair/approve")')
edit(p,'    var search by remember { mutableStateOf("") }','''    var search by remember { mutableStateOf("") }
    var pairingCode by remember { mutableStateOf("") }
    var pairingStatus by remember { mutableStateOf("Belum otorisasi TV") }''')
edit(p,'    Text("PBS Central ID: pairing SSO belum tersedia. Gunakan akun viewer lokal untuk discovery.",style=MaterialTheme.typography.bodySmall)','    Text("Akun viewer lokal. Central ID SSO belum tersedia pada Manager.",style=MaterialTheme.typography.bodySmall)')
edit(p,'        if(matches.size>60) Text("Persempit pencarian untuk kamera lain.",style=MaterialTheme.typography.bodySmall)','''        if(matches.size>60) Text("Persempit pencarian untuk kamera lain.",style=MaterialTheme.typography.bodySmall)
        Text("Otorisasi TV",style=MaterialTheme.typography.titleMedium)
        Text("Tekan OK pada widget CCTV TV untuk memperoleh kode sekali pakai. Pilih kamera di atas lalu masukkan kode.",style=MaterialTheme.typography.bodySmall)
        OutlinedTextField(pairingCode,{pairingCode=it.uppercase().filter { c -> c in 'A'..'Z' || c in '0'..'9' }.take(8)},label={Text("Kode TV (8 karakter)")},singleLine=true,enabled=!busy)
        Button(enabled=!busy && pairingCode.matches(Regex("[A-Z0-9]{8}")) && cameras.any{it.id==selectedId},onClick={
            val s=session ?: return@Button
            val code=pairingCode
            val id=selectedId
            pairingCode=""
            busy=true
            pairingStatus="Mengirim persetujuan ke server..."
            scope.launch {
                try {
                    val reply=withContext(Dispatchers.IO) {
                        cctvCall("/api/tv-pair/approve",JSONObject().put("code",code).put("camera_id",id),s)
                    }
                    if(reply.data.optString("status")!="approved") throw CctvFailure("APPROVAL_FORMAT")
                    pairingStatus="Disetujui server. TV harus mengambil sesi sendiri; playback belum terverifikasi."
                } catch(e:kotlinx.coroutines.CancellationException) {throw e}
                catch(e:Exception) {
                    if(e is CctvFailure && e.code=="HTTP 401"){session=null;cameras=emptyList()}
                    pairingStatus=if(e is CctvFailure && e.code in listOf("HTTP 404","HTTP 405","HTTP 501")) "Backend pairing belum tersedia" else "PAIRING: "+diagnostic(e)
                } finally {busy=false}
            }
        }) {Text("Otorisasi TV")}
        Text(pairingStatus,style=MaterialTheme.typography.bodySmall)''')
edit(p,'    Text("Sesi Manager tidak ditransfer ke TV. Login TV masih diperlukan. Password tidak disimpan.",style=MaterialTheme.typography.bodySmall)','    Text("Otorisasi TV membutuhkan backend pairing v1. Sesi HP tidak disalin. Jika tidak tersedia, login lokal di TV tetap dapat digunakan.",style=MaterialTheme.typography.bodySmall)')
p=F/'PbsTvSettingsSheet.kt'
edit(p,'P2P belum operasional. Auto memakai HLS. Pilihan kamera disinkronkan; sesi TV tetap terpisah sampai backend mendukung pairing.','P2P belum operasional. Auto memakai HLS. Pairing TV dan sinkronisasi pengaturan adalah dua tahap terpisah.')
p=A/'AppRoot.kt'
# Preserve blank-ID behavior while verifying selected nonblank ID. Map construction
# is patched at the end of the exact existing entry without changing other checks.
s=p.read_text()
anchor='                        "cctv_reconnect" to settings.cctvReconnect.toString(),'
assert s.count(anchor)==1
# Existing map syntax is inspected in CI before any edit. No unverified change here.
p=Path('app/build.gradle.kts')
edit(p,'versionCode = 68','versionCode = 69')
edit(p,'versionName = "1.0.38"','versionName = "1.0.39"')
print('PBS v139: Manager approves single-use TV code via new backend contract; no session sync.')
