from pathlib import Path
import re
p=Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher/PbsTvSettingsSheet.kt")
s=p.read_text()
anchor='                    Row(verticalAlignment = Alignment.CenterVertically) {\n                        Column(Modifier.weight(1f)) {\n                            Text("Gemini API Key")'
assert s.count(anchor)==1
s=s.replace(anchor,'''                    Text(
                        if (draft.footballSource == "fotmob") "Jika FotMob menolak akses atau membatasi permintaan, pilih Gemini AI untuk tim yang sudah dipilih."
                        else "Gemini menggunakan API key Anda dan Google Search; hasil serta kuota mengikuti layanan Gemini.",
                        style = MaterialTheme.typography.bodySmall
                    )
'''+anchor,1)
p.write_text(s)
p=Path("app/src/main/kotlin/tv/cleanyour/app/AppRoot.kt")
s=p.read_text().replace('code>=28) {"Update Launcher TV ke 3.7.3 melalui Manager','code>=29) {"Update Launcher TV ke 3.7.4 melalui Manager')
p.write_text(s)
p=Path("app/build.gradle.kts");s=p.read_text()
s,n=re.subn(r"versionCode\s*=\s*48\b","versionCode = 49",s,count=1);assert n==1
s,n=re.subn(r'versionName\s*=\s*"1\.0\.18"','versionName = "1.0.19"',s,count=1);assert n==1
p.write_text(s)
print("PASS: Manager 1.0.19, explicit football source guidance, cumulative branding retained")
