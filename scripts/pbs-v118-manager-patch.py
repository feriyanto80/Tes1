from pathlib import Path
import re,shutil
F=Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
A=Path("app/src/main/kotlin/tv/cleanyour/app")
def edit(p,a,b,count=1):
    s=p.read_text();assert s.count(a)==count,(str(p),a[:120],s.count(a),count);p.write_text(s.replace(a,b))
src=Path("../source/launcher/app/src/main/assets/pbs-default-brand.webp")
assert src.is_file()
dst=Path("app/src/main/assets/pbs-default-brand.webp");dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
# Preserve password gate in panel and AppRoot. Add independent name and text scale.
old="(String,ByteArray?,Int,Boolean,(Boolean,String)->Unit)->Unit"
new="(String,ByteArray?,Int,Boolean,String,Int,(Boolean,String)->Unit)->Unit"
for path in [F/"PbsBrandLogoPanel.kt",F/"HomeScreen.kt",F/"LookSheet.kt"]:
    edit(path,old,new)
for path in [F/"HomeScreen.kt",F/"LookSheet.kt"]:
    edit(path,'{ _,_,_,_,done -> done(false,"Sinkronisasi logo belum tersedia.") }','{ _,_,_,_,_,_,done -> done(false,"Sinkronisasi logo belum tersedia.") }')
p=F/"PbsBrandLogoPanel.kt"
edit(p,"import androidx.compose.foundation.Image","""import androidx.compose.foundation.Image
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.platform.LocalContext""")
edit(p,'    var size by remember { mutableStateOf(100f) }','''    val context=LocalContext.current
    var company by remember { mutableStateOf("PT. PANCA BASWARA SAKTI") }
    var textSize by remember { mutableStateOf(100f) }
    var size by remember { mutableStateOf(100f) }''')
edit(p,'text={Column(verticalArrangement=Arrangement.spacedBy(8.dp)) {','text={Column(Modifier.heightIn(max=510.dp).verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(8.dp)) {')
edit(p,'else Text("Pilih PNG/JPG dari HP, atau atur ukuran logo yang sudah ada di TV.")','else Text("Logo PBS tersedia sebagai bawaan Launcher. Pilih logo baru atau gunakan kembali logo PBS.")')
edit(p,'            Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){','''            OutlinedButton(enabled=!busy,onClick={
                val result=runCatching {
                    val bitmap=context.assets.open("pbs-default-brand.webp").use { BitmapFactory.decodeStream(it) } ?: error("Logo bawaan tidak tersedia.")
                    val out=java.io.ByteArrayOutputStream()
                    try { check(bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG,100,out));out.toByteArray() }
                    finally { bitmap.recycle() }
                }
                if(result.isSuccess){
                    bytes=result.getOrNull();company="PT. PANCA BASWARA SAKTI";size=100f;textSize=100f;enabled=true
                    status="Logo PBS bawaan siap disinkronkan."
                }else status=result.exceptionOrNull()?.message?:"Gagal membaca logo."
            },modifier=Modifier.fillMaxWidth()){Text("Gunakan logo PBS bawaan")}
            OutlinedTextField(company,{company=it.take(80)},label={Text("Nama perusahaan")},singleLine=true,enabled=!busy)
            Text("Ukuran tulisan: "+textSize.toInt()+"%")
            Slider(textSize,{textSize=it},valueRange=60f..140f,steps=15,enabled=!busy)
            Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){''')
edit(p,"onSave(password,bytes,size.toInt(),enabled){","onSave(password,bytes,size.toInt(),enabled,company,textSize.toInt()){")
edit(p,'Logo disesuaikan dengan ruang di atas Setelan.','Nama dan logo rata kanan di atas Setelan; ukuran disesuaikan dengan ruang TV.')
p=A/"AppRoot.kt"
edit(p,'onSaveLogo = { password, image, size, enabled, done ->','onSaveLogo = { password, image, size, enabled, company, textSize, done ->')
edit(p,'syncPbsBrandLogo(graph,TvId(key.tvId),image,size,enabled)','syncPbsBrandLogo(graph,TvId(key.tvId),image,size,enabled,company,textSize)')
edit(p,'private suspend fun syncPbsBrandLogo(graph:AppGraph,tvId:TvId,image:ByteArray?,size:Int,enabled:Boolean) {','private suspend fun syncPbsBrandLogo(graph:AppGraph,tvId:TvId,image:ByteArray?,size:Int,enabled:Boolean,company:String,textSize:Int) {')
edit(p,'    require(size in 40..140){"Ukuran logo tidak valid."}','    require(size in 40..140 && textSize in 60..140 && company.length<=80){"Pengaturan branding tidak valid."}')
edit(p,'require(code!=null && code>=27) {"Launcher TV belum mendukung jalur logo baru. Update Launcher ke 3.7.2 melalui Manager, lalu coba lagi."}','require(code!=null && code>=28) {"Update Launcher TV ke 3.7.3 melalui Manager, lalu coba lagi."}')
edit(p,'JSONObject().put("size",size).put("enabled",enabled).toString()','JSONObject().put("size",size).put("enabled",enabled).put("company",company).put("textSize",textSize).toString()')
assert "PbsLogoGate.matches(password)" in p.read_text()
p=Path("app/build.gradle.kts");s=p.read_text()
s,n=re.subn(r"versionCode\s*=\s*47\b","versionCode = 48",s,count=1);assert n==1
s,n=re.subn(r'versionName\s*=\s*"1\.0\.17"','versionName = "1.0.18"',s,count=1);assert n==1
p.write_text(s)
print("PASS: password-gated branding, PBS reset, text and logo scale, Manager 1.0.18")
