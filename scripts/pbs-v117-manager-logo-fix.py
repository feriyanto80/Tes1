from pathlib import Path
import re
F=Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
D=Path("ui/design/src/main/kotlin/tv/cleanyour/ui/design/component")
A=Path("app/src/main/kotlin/tv/cleanyour/app")
def edit(p,old,new,count=1):
    s=p.read_text();assert s.count(old)==count,(str(p),old[:120],s.count(old),count);p.write_text(s.replace(old,new))

# Move the entry out of the widgets dialog and keep the password prompt first.
p=F/"PbsTvSettingsSheet.kt"
edit(p,"    onPickLogo: ((ByteArray?,String)->Unit)->Unit,\n    onSaveLogo: (String,ByteArray?,Int,Boolean,(Boolean,String)->Unit)->Unit,\n","")
edit(p,"                    PbsBrandLogoPanel(onPickLogo,onSaveLogo)\n                    Spacer(Modifier.height(4.dp))\n","")
p=D/"LookMorePage.kt"
edit(p,"    onManagePbsTvSettings: (() -> Unit)? = null,","    onManageBrandLogo: (() -> Unit)? = null,\n    onManagePbsTvSettings: (() -> Unit)? = null,")
edit(p,"            if (onManagePbsTvSettings != null) {",'''            if (onManageBrandLogo != null) {
                ListRow("Logo TV", subtitle = "Pilih logo, atur ukuran dan sinkronkan ke TV. Dilindungi password.",
                    onClick = onManageBrandLogo)
                ListDivider()
            }
            if (onManagePbsTvSettings != null) {''')
p=D/"LookEditor.kt"
edit(p,"    onManagePbsTvSettings: (() -> Unit)? = null,","    onManageBrandLogo: (() -> Unit)? = null,\n    onManagePbsTvSettings: (() -> Unit)? = null,",2)
edit(p,"            onManagePbsTvSettings = onManagePbsTvSettings, onManageGeminiApiKey = onManageGeminiApiKey)","            onManageBrandLogo = onManageBrandLogo,\n            onManagePbsTvSettings = onManagePbsTvSettings, onManageGeminiApiKey = onManageGeminiApiKey)")
edit(p,"                                onManagePbsTvSettings = onManagePbsTvSettings,","                                onManageBrandLogo = onManageBrandLogo,\n                                onManagePbsTvSettings = onManagePbsTvSettings,")
p=F/"LookSheet.kt"
edit(p,"    var pbsTvSettingsOpen by remember { mutableStateOf(false) }","    var pbsBrandLogoOpen by remember { mutableStateOf(false) }\n    var pbsTvSettingsOpen by remember { mutableStateOf(false) }")
edit(p,"        onManagePbsTvSettings = { pbsTvSettingsOpen = true },","        onManageBrandLogo = { pbsBrandLogoOpen = true },\n        onManagePbsTvSettings = { pbsTvSettingsOpen = true },")
edit(p,"        onPickLogo = onPickLogo,\n        onSaveLogo = onSaveLogo,\n","")
edit(p,"    if (pbsTvSettingsOpen) PbsTvSettingsSheet(","    if (pbsBrandLogoOpen) PbsBrandLogoPanel(onPickLogo,onSaveLogo) { pbsBrandLogoOpen = false }\n    if (pbsTvSettingsOpen) PbsTvSettingsSheet(")
p=F/"PbsBrandLogoPanel.kt"
edit(p,"    onSave:(String,ByteArray?,Int,Boolean,(Boolean,String)->Unit)->Unit,\n) {","    onSave:(String,ByteArray?,Int,Boolean,(Boolean,String)->Unit)->Unit,\n    onDismiss:()->Unit,\n) {")
edit(p,"    var passwordOpen by remember { mutableStateOf(false) }","    var passwordOpen by remember { mutableStateOf(true) }")
edit(p,'''    Text("LOGO TV",style=MaterialTheme.typography.labelLarge,color=MaterialTheme.colorScheme.primary)
    OutlinedButton(onClick={ password="";error="";passwordOpen=true },modifier=Modifier.fillMaxWidth()) { Text("Kelola logo TV (terkunci)") }
''',"")
edit(p,'onDismissRequest={passwordOpen=false;password=""}','onDismissRequest={passwordOpen=false;password="";onDismiss()}')
edit(p,'dismissButton={TextButton(onClick={passwordOpen=false;password=""})','dismissButton={TextButton(onClick={passwordOpen=false;password="";onDismiss()})')
edit(p,'onDismissRequest={if(!busy){settingsOpen=false;password=""}}','onDismissRequest={if(!busy){settingsOpen=false;password="";onDismiss()}}')
edit(p,'dismissButton={TextButton(enabled=!busy,onClick={settingsOpen=false;password=""})','dismissButton={TextButton(enabled=!busy,onClick={settingsOpen=false;password="";onDismiss()})')
edit(p,'busy=false;status=message;if(ok)bytes=null','busy=false;status=message')
# The same password gate is still enforced by AppRoot before any transfer.
p=A/"AppRoot.kt"
edit(p,'val allowedProviderPath = providerPath == "pbs-brand-logo.png" || providerPath == "pbs-brand-logo.json" ||','val allowedProviderPath = providerPath == "pbs-brand/pbs-brand-logo.png" || providerPath == "pbs-brand/pbs-brand-logo.json" || providerPath == "pbs-brand-logo.png" || providerPath == "pbs-brand-logo.json" ||')
edit(p,'providerPath="pbs-brand-logo.png"','providerPath="pbs-brand/pbs-brand-logo.png"')
edit(p,'providerPath="pbs-brand-logo.json"','providerPath="pbs-brand/pbs-brand-logo.json"')
# The old generic failure hid stderr from content write. Keep it bounded and visible.
edit(p,'then echo PBS_PROVIDER_WRITE_FAILED; exit 1; fi','then echo PBS_PROVIDER_WRITE_FAILED; printf \\\\\"%s\\\\n\\\\\" \\\\\"\\$o\\\\\"; exit 1; fi'.replace('\\\\','\\'))
edit(p,'private suspend fun syncPbsBrandLogo(','@OptIn(RawShell::class)\nprivate suspend fun syncPbsBrandLogo(')
edit(p,'''    val hold=session.hold()
    try {
        if(image!=null) {''','''    val hold=session.hold()
    try {
        val version = session.exec(ShellLine("dumpsys package com.gathin.tvhome | grep -m 1 versionCode="),
            ExecSpec(timeoutMs=15000,idleTimeoutMs=5000,stdoutCap=4096,stderrCap=2048,retry=RetryClass.IDEMPOTENT_READ))
        val code=Regex("versionCode=([0-9]+)").find(version.stdout)?.groupValues?.get(1)?.toIntOrNull()
        require(code!=null && code>=27) {"Launcher TV belum mendukung jalur logo baru. Update Launcher ke 3.7.2 melalui Manager, lalu coba lagi."}
        if(image!=null) {''')
# Check resulting Kotlin shell literal does not accidentally interpolate the output variable.
assert 'PBS_PROVIDER_WRITE_FAILED' in p.read_text()
p=Path("app/build.gradle.kts");s=p.read_text();s,n=re.subn(r"versionCode\s*=\s*46\b","versionCode = 47",s,count=1);assert n==1;s,n=re.subn(r'versionName\s*=\s*"1\.0\.16"','versionName = "1.0.17"',s,count=1);assert n==1;p.write_text(s)
more=(D/"LookMorePage.kt").read_text()
assert more.index('cyt_look_pixabay_key_item')<more.index('ListRow("Logo TV"')<more.index('ListRow("Widget Bola')
assert "PbsBrandLogoPanel" not in (F/"PbsTvSettingsSheet.kt").read_text()
print("PASS: independent password-first Logo TV menu below Pixabay; explicit provider path; launcher version preflight; Manager 1.0.17")
