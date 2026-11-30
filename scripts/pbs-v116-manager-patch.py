from pathlib import Path
import re,shutil
F=Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
A=Path("app/src/main/kotlin/tv/cleanyour/app")
def edit(p,old,new):
    s=p.read_text();assert s.count(old)==1,(str(p),old[:100],s.count(old));p.write_text(s.replace(old,new,1))
# Use precisely the same postal shards, names and elevation as Launcher.
src=Path("../source/launcher/app/src/main/assets/postal")
assert (src/"13.json").is_file()
dst=Path("app/src/main/assets/postal")
shutil.copytree(src,dst,dirs_exist_ok=True)
(F/"PbsPostalLocation.kt").write_text(r'''package tv.cleanyour.feature.launcher

import android.content.Context
import org.json.JSONArray
import kotlin.math.*
import java.util.Locale

internal data class PbsPostalPlace(val code:String,val village:String,val district:String,val regency:String,val lat:Double,val lon:Double,val elev:Double) {
    val label get() = listOf(village,district,regency).filter { it.isNotBlank() }.joinToString(", ")
    val place get() = if(regency.isBlank()) village else "$village, $regency"
    fun applyTo(draft:PbsTvSettings)=draft.copy(
        prayerName=place,
        prayerLat=String.format(Locale.US,"%.6f",lat),
        prayerLon=String.format(Locale.US,"%.6f",lon),
        prayerElev=String.format(Locale.US,"%.1f",elev.coerceIn(-500.0,9000.0)))
}
internal object PbsPostalLocation {
    private fun read(context:Context,file:String):List<PbsPostalPlace> {
        val array=JSONArray(context.assets.open("postal/$file").bufferedReader().use{it.readText()})
        return (0 until array.length()).mapNotNull { i ->
            val p=array.optJSONObject(i) ?: return@mapNotNull null
            val lat=p.optDouble("latitude");val lon=p.optDouble("longitude")
            if(!lat.isFinite()||!lon.isFinite())return@mapNotNull null
            PbsPostalPlace(p.optInt("code").toString().padStart(5,'0'),p.optString("village"),p.optString("district"),p.optString("regency"),lat,lon,p.optDouble("elevation",0.0).takeIf{it.isFinite()}?:0.0)
        }
    }
    fun search(context:Context,code:String):List<PbsPostalPlace> {
        require(code.matches(Regex("[0-9]{5}"))){"Kode pos harus 5 angka"}
        return runCatching{read(context,code.take(2)+".json")}.getOrDefault(emptyList()).filter{it.code==code}.take(60)
    }
    private fun distance(p:PbsPostalPlace,lat:Double,lon:Double):Double {
        val a=Math.toRadians(p.lat-lat);val b=Math.toRadians(p.lon-lon)
        val h=sin(a/2).pow(2)+cos(Math.toRadians(lat))*cos(Math.toRadians(p.lat))*sin(b/2).pow(2)
        return 12742.0*asin(sqrt(h.coerceIn(0.0,1.0)))
    }
    fun nearest(context:Context,lat:Double,lon:Double,code:String?):PbsPostalPlace? {
        if(code!=null&&code.matches(Regex("[0-9]{5}"))) {
            val near=search(context,code).minByOrNull{distance(it,lat,lon)}
            if(near!=null&&distance(near,lat,lon)<=20)return near
        }
        var best:PbsPostalPlace?=null;var km=Double.MAX_VALUE
        for(file in context.assets.list("postal").orEmpty().filter{it.matches(Regex("[0-9]{2}[.]json"))}) {
            for(p in runCatching{read(context,file)}.getOrDefault(emptyList())) {
                val d=distance(p,lat,lon)
                if(d<km){best=p;km=d}
            }
        }
        return best?.takeIf{km<=30}
    }
}
''')
p=F/"PbsTvSettingsSheet.kt";s=p.read_text()
# Select matching postal village for GPS, rather than using inconsistent geocoder labels.
start=s.index("                    val place = withContext(Dispatchers.IO) {")
end=s.index("                    locationStatus = \"Lokasi HP terisi: \" + label",start)+len("                    locationStatus = \"Lokasi HP terisi: \" + label")
s=s[:start]+'''                    val place = withContext(Dispatchers.IO) {
                        val code = runCatching {
                            if (!Geocoder.isPresent()) null else Geocoder(context, Locale("id", "ID"))
                                .getFromLocation(location.latitude, location.longitude, 1)?.firstOrNull()?.postalCode
                        }.getOrNull()
                        PbsPostalLocation.nearest(context,location.latitude,location.longitude,code)
                    }
                    if (place != null) {
                        draft = place.applyTo(draft)
                        postalCode = place.code
                        locationStatus = "Lokasi HP terisi: " + place.place
                    } else {
                        locationStatus = "Desa/kelurahan GPS tidak ditemukan. Gunakan kode pos."
                    }
                    locationBusy = false'''+s[end:]
old='    val context = LocalContext.current\n    val scope = rememberCoroutineScope()'
assert s.count(old)==1
s=s.replace(old,'''    val context = LocalContext.current
    var postalCode by remember { mutableStateOf("") }
    var postalResults by remember { mutableStateOf<List<PbsPostalPlace>>(emptyList()) }
    val scope = rememberCoroutineScope()''',1)
start=s.index('                    OutlinedTextField(draft.prayerName')
end=s.index('                    Text("Koreksi waktu sholat',start)
s=s[:start]+'''                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        OutlinedTextField(postalCode, { postalCode = it.filter(Char::isDigit).take(5); postalResults = emptyList() },
                            Modifier.weight(1f), singleLine = true, label = { Text("Kode pos (5 angka)") })
                        Button(enabled = !locationBusy && postalCode.length == 5, onClick = {
                            scope.launch {
                                locationBusy=true
                                try {
                                    postalResults=withContext(Dispatchers.IO){PbsPostalLocation.search(context,postalCode)}
                                    locationStatus=if(postalResults.isEmpty()) "Kode pos tidak ditemukan." else "Pilih desa/kelurahan."
                                } finally { locationBusy=false }
                            }
                        }) { Text("Cari") }
                    }
                    if (postalResults.isNotEmpty()) {
                        Column(Modifier.fillMaxWidth().heightIn(max=180.dp).verticalScroll(rememberScrollState())) {
                            postalResults.forEach { place ->
                                TextButton(onClick={
                                    draft=place.applyTo(draft)
                                    postalCode=place.code
                                    postalResults=emptyList()
                                    locationStatus="Lokasi dipilih: "+place.place
                                },modifier=Modifier.fillMaxWidth()){Text(place.label)}
                            }
                        }
                    }
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(enabled = !locationBusy, onClick = {
                            if (hasPhoneLocationPermission) fetchPhoneLocation()
                            else onRequestLocationPermission { granted ->
                                if (granted) fetchPhoneLocation()
                                else locationStatus = "Izin lokasi ditolak. Aktifkan izin Lokasi untuk Manager di pengaturan Android."
                            }
                        }) {
                            if (locationBusy) CircularProgressIndicator(Modifier.size(16.dp), strokeWidth = 2.dp)
                            else Text("Ambil GPS HP")
                        }
                        TextButton(onClick={
                            runCatching { context.startActivity(android.content.Intent(android.provider.Settings.ACTION_LOCATION_SOURCE_SETTINGS).addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK)) }
                        }) { Text("Aktifkan lokasi") }
                    }
                    if (draft.prayerName.isNotBlank()) Text("Lokasi: "+draft.prayerName)
                    if (draft.prayerLat.isNotBlank() && draft.prayerLon.isNotBlank())
                        Text("Koordinat: "+draft.prayerLat+", "+draft.prayerLon+" · Elevasi "+draft.prayerElev+" m",style=MaterialTheme.typography.bodySmall)
                    if (locationStatus.isNotBlank()) Text(locationStatus, style = MaterialTheme.typography.bodySmall)
'''+s[end:]
# Place logo controls inside existing TV control centre, protected every time.
old='    onRequestLocationPermission: ((Boolean) -> Unit) -> Unit,\n'
assert s.count(old)==1
s=s.replace(old,old+'''    onPickLogo: ((ByteArray?,String)->Unit)->Unit,
    onSaveLogo: (String,ByteArray?,Int,Boolean,(Boolean,String)->Unit)->Unit,
''',1)
old='                    Text("JADWAL BOLA",'
assert s.count(old)==1
s=s.replace(old,'''                    PbsBrandLogoPanel(onPickLogo,onSaveLogo)
                    Spacer(Modifier.height(4.dp))
'''+old,1)
p.write_text(s)
# Add fused provider alongside native GPS/network; no forced Android permission.
p=F/"PbsPhoneLocation.kt"
edit(p,'listOf(LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER)','listOf("fused", LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER)')
(F/"PbsBrandLogoPanel.kt").write_text(r'''package tv.cleanyour.feature.launcher

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import java.security.MessageDigest

// Local UI PIN gate; it is not a cryptographic TV or ADB access-control boundary.
object PbsLogoGate {
    private const val HASH="ffcc29b7bfbd620908e736819aa263c65853931934412aa9cb7d95545a3bd946"
    fun matches(value:String):Boolean {
        val digest=MessageDigest.getInstance("SHA-256").digest(("PBS-CleanYourTV-Logo-v116:"+value).toByteArray(Charsets.UTF_8))
        val hex=digest.joinToString(""){"%02x".format(it.toInt() and 255)}
        return MessageDigest.isEqual(hex.toByteArray(),HASH.toByteArray())
    }
}
@Composable
internal fun PbsBrandLogoPanel(
    onPick:((ByteArray?,String)->Unit)->Unit,
    onSave:(String,ByteArray?,Int,Boolean,(Boolean,String)->Unit)->Unit,
) {
    var passwordOpen by remember { mutableStateOf(false) }
    var settingsOpen by remember { mutableStateOf(false) }
    var password by remember { mutableStateOf("") }
    var error by remember { mutableStateOf("") }
    var bytes by remember { mutableStateOf<ByteArray?>(null) }
    var size by remember { mutableStateOf(100f) }
    var enabled by remember { mutableStateOf(true) }
    var busy by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("") }
    Text("LOGO TV",style=MaterialTheme.typography.labelLarge,color=MaterialTheme.colorScheme.primary)
    OutlinedButton(onClick={ password="";error="";passwordOpen=true },modifier=Modifier.fillMaxWidth()) { Text("Kelola logo TV (terkunci)") }
    if(passwordOpen) AlertDialog(
        onDismissRequest={passwordOpen=false;password=""},
        title={Text("Password logo TV")},
        text={Column {
            OutlinedTextField(password,{password=it;error=""},singleLine=true,label={Text("Password")},visualTransformation=PasswordVisualTransformation())
            if(error.isNotEmpty())Text(error,color=MaterialTheme.colorScheme.error)
        }},
        confirmButton={TextButton(onClick={
            if(PbsLogoGate.matches(password)){passwordOpen=false;settingsOpen=true;status=""}
            else error="Password salah."
        }){Text("Buka")}},
        dismissButton={TextButton(onClick={passwordOpen=false;password=""}){Text("Batal")}})
    if(settingsOpen) AlertDialog(
        onDismissRequest={if(!busy){settingsOpen=false;password=""}},
        title={Text("Logo TV")},
        text={Column(verticalArrangement=Arrangement.spacedBy(8.dp)) {
            val bmp=remember(bytes){bytes?.let{BitmapFactory.decodeByteArray(it,0,it.size)}}
            if(bmp!=null) Image(bmp.asImageBitmap(),contentDescription="Preview logo",modifier=Modifier.fillMaxWidth().height(100.dp),contentScale=ContentScale.Fit)
            else Text("Pilih PNG/JPG dari HP, atau atur ukuran logo yang sudah ada di TV.")
            OutlinedButton(enabled=!busy,onClick={
                busy=true
                onPick{image,message->busy=false;if(image!=null)bytes=image;status=message}
            },modifier=Modifier.fillMaxWidth()){Text("Pilih Logo")}
            Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
                Text("Tampilkan logo",Modifier.weight(1f));Switch(enabled,{enabled=it},enabled=!busy)
            }
            Text("Ukuran logo: "+size.toInt()+"%")
            Slider(size,{size=it},valueRange=40f..140f,steps=19,enabled=!busy)
            Text("Logo disesuaikan dengan ruang di atas Setelan.",style=MaterialTheme.typography.bodySmall)
            if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
            if(status.isNotEmpty())Text(status,style=MaterialTheme.typography.bodySmall)
        }},
        confirmButton={TextButton(enabled=!busy,onClick={
            busy=true;status="Mengirim logo ke TV..."
            onSave(password,bytes,size.toInt(),enabled){ok,message->busy=false;status=message;if(ok)bytes=null}
        }){Text("Simpan & Sync ke TV")}},
        dismissButton={TextButton(enabled=!busy,onClick={settingsOpen=false;password=""}){Text("Tutup")}})
}
''')
# Route callbacks through the existing Manager settings graph.
for p in [F/"HomeScreen.kt",F/"LookSheet.kt"]:
    edit(p,'    onRequestLocationPermission: ((Boolean) -> Unit) -> Unit = { result -> result(false) },\n','''    onRequestLocationPermission: ((Boolean) -> Unit) -> Unit = { result -> result(false) },
    onPickLogo: ((ByteArray?,String)->Unit)->Unit = { done -> done(null,"Pemilih logo belum tersedia.") },
    onSaveLogo: (String,ByteArray?,Int,Boolean,(Boolean,String)->Unit)->Unit = { _,_,_,_,done -> done(false,"Sinkronisasi logo belum tersedia.") },
''')
edit(F/"HomeScreen.kt","        onRequestLocationPermission,\n    )","        onRequestLocationPermission, onPickLogo, onSaveLogo,\n    )")
edit(F/"LookSheet.kt","        onRequestLocationPermission = onRequestLocationPermission,\n","        onRequestLocationPermission = onRequestLocationPermission,\n        onPickLogo = onPickLogo,\n        onSaveLogo = onSaveLogo,\n")
p=A/"AppRoot.kt"
edit(p,'    var pendingAdzanRequest by remember','''    var pendingLogoDone by remember { mutableStateOf<((ByteArray?,String)->Unit)?>(null) }
    val pickBrandLogo = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        val done=pendingLogoDone
        pendingLogoDone=null
        if(uri==null)done?.invoke(null,"Pemilihan logo dibatalkan.")
        else scope.launch {
            val result=runCatching { withContext(Dispatchers.IO) {
                val bounds=android.graphics.BitmapFactory.Options().apply { inJustDecodeBounds=true }
                context.contentResolver.openInputStream(uri)?.use { android.graphics.BitmapFactory.decodeStream(it,null,bounds) }
                require(bounds.outWidth>0&&bounds.outHeight>0){"File bukan gambar yang didukung."}
                var sample=1
                while(maxOf(bounds.outWidth,bounds.outHeight)/sample>1024)sample*=2
                val opts=android.graphics.BitmapFactory.Options().apply{inSampleSize=sample}
                val bitmap=context.contentResolver.openInputStream(uri)?.use{android.graphics.BitmapFactory.decodeStream(it,null,opts)} ?: error("Gambar tidak bisa dibaca.")
                try {
                    val output=ByteArrayOutputStream()
                    check(bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG,100,output))
                    output.toByteArray().also{require(it.size<=2*1024*1024){"Logo terlalu besar. Gunakan PNG sederhana."}}
                }finally{bitmap.recycle()}
            }}
            done?.invoke(result.getOrNull(),if(result.isSuccess)"Logo siap dipreview." else result.exceptionOrNull()?.message?:"Gagal membuka logo.")
        }
    }
    var pendingAdzanRequest by remember''')
edit(p,'                        onRequestLocationPermission = requestPbsLocationPermission)', '''                        onRequestLocationPermission = requestPbsLocationPermission,
                        onPickLogo = { done -> pendingLogoDone=done;pickBrandLogo.launch(arrayOf("image/*")) },
                        onSaveLogo = { password, image, size, enabled, done ->
                            scope.launch {
                                val result=runCatching {
                                    require(tv.cleanyour.feature.launcher.PbsLogoGate.matches(password)){"Password salah."}
                                    syncPbsBrandLogo(graph,TvId(key.tvId),image,size,enabled)
                                }
                                done(result.isSuccess,if(result.isSuccess)"Logo dikirim dan diverifikasi di TV." else result.exceptionOrNull()?.message?:"Sinkronisasi logo gagal.")
                            }
                        })''')
edit(p,'    val allowedProviderPath = providerPath == "adzan.mp3"','    val allowedProviderPath = providerPath == "pbs-brand-logo.png" || providerPath == "pbs-brand-logo.json" || providerPath == "adzan.mp3"')
with p.open("a") as f:f.write(r'''
private suspend fun syncPbsBrandLogo(graph:AppGraph,tvId:TvId,image:ByteArray?,size:Int,enabled:Boolean) {
    require(size in 40..140){"Ukuran logo tidak valid."}
    val session=pbsTvSession(graph,tvId)
    val hold=session.hold()
    try {
        if(image!=null) {
            require(image.size in 1..2097152){"File logo terlalu besar."}
            writePbsWallpaperViaThemeProvider(graph,session,"pbs-brand-logo.png",image,providerPath="pbs-brand-logo.png")
        }
        val data=JSONObject().put("size",size).put("enabled",enabled).toString().toByteArray(Charsets.UTF_8)
        writePbsWallpaperViaThemeProvider(graph,session,"pbs-brand-logo.json",data,providerPath="pbs-brand-logo.json")
    }finally{hold.close()}
}
''')
p=Path("app/build.gradle.kts");s=p.read_text();s,n=re.subn(r"versionCode\s*=\s*45\b","versionCode = 46",s,count=1);assert n==1;s,n=re.subn(r'versionName\s*=\s*"1\.0\.15"','versionName = "1.0.16"',s,count=1);assert n==1;p.write_text(s)
print("PASS: password-gated Manager logo, shared offline postcode index, GPS village match, Manager 1.0.16")
