from pathlib import Path
import re

F = Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
p = F / "PbsCameraDiscovery.kt"
s = p.read_text()

def edit(old, new, label):
    global s
    n = s.count(old)
    if n != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {n}")
    s = s.replace(old, new, 1)

edit('setOf("/api/login","/api/state","/api/logout","/api/tv-pair/approve")',
     'setOf("/api/login","/api/state","/api/logout")',
     "remove pairing approval endpoint")
s = s.replace('    var pairingCode by remember { mutableStateOf("") }\n', "", 1)
s = s.replace('    var pairingStatus by remember { mutableStateOf("Belum otorisasi TV") }\n', "", 1)
pattern = re.compile(r'\n\s*Text\("Otorisasi TV".*?\n\s*Text\(pairingStatus,style=MaterialTheme\.typography\.bodySmall\)', re.S)
s, n = pattern.subn("", s, count=1)
if n != 1:
    raise RuntimeError("Could not remove manual pairing-code UI")
edit('Otorisasi TV membutuhkan backend pairing v1. Sesi HP tidak disalin. Jika tidak tersedia, login lokal di TV tetap dapat digunakan.',
     'Tidak ada kode pairing. Login viewer dilakukan satu kali langsung di TV; kredensial dan sesi disimpan terenkripsi oleh Android Keystore, lalu dipulihkan otomatis saat TV dibuka kembali.',
     "explain zero pairing and persistent TV login")
p.write_text(s)

p = F / "PbsTvSettingsSheet.kt"
s = p.read_text()
old = "P2P belum operasional. Auto memakai HLS. Pairing TV dan sinkronisasi pengaturan adalah dua tahap terpisah."
new = "CCTV menggunakan HLS. Login viewer dilakukan satu kali langsung di TV; sesi dipulihkan otomatis. Tidak ada kode pairing."
if s.count(old) != 1:
    raise RuntimeError("Manager CCTV description anchor mismatch")
p.write_text(s.replace(old, new, 1))

p = Path("app/build.gradle.kts")
s = p.read_text()
if s.count("versionCode = 69") != 1 or s.count('versionName = "1.0.39"') != 1:
    raise RuntimeError("Manager v1.0.40 version anchor mismatch")
s = s.replace("versionCode = 69", "versionCode = 70", 1)
s = s.replace('versionName = "1.0.39"', 'versionName = "1.0.40"', 1)
p.write_text(s)

checks = {
    "Manager has no pairing code field": "pairingCode" not in (F / "PbsCameraDiscovery.kt").read_text(),
    "Manager has no pairing endpoint": "tv-pair/" not in (F / "PbsCameraDiscovery.kt").read_text(),
    "Manager explains one-time login and secure session": "Tidak ada kode pairing" in (F / "PbsCameraDiscovery.kt").read_text(),
    "Manager v1.0.40": "versionCode = 70" in p.read_text() and 'versionName = "1.0.40"' in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.40 Manager patch checks failed")
print("PBS CleanYourTV v1.0.40 Manager patch applied.")
