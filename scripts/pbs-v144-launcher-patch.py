from pathlib import Path

p = Path("launcher/app/build.gradle")
s = p.read_text()
if s.count("versionCode 53") != 1 or s.count("versionName '3.9.8'") != 1:
    raise RuntimeError("Launcher v1.0.43 baseline mismatch")
s = s.replace("versionCode 53", "versionCode 54", 1).replace("versionName '3.9.8'", "versionName '3.9.9'", 1)
p.write_text(s)

# P2P remains explicitly gated: the inspected public AAR has no verified
# redistribution grant and no successful camera-family/first-frame proof.
p = Path("launcher/app/src/main/java/com/gathin/tvhome/PbsCctv.java")
s = p.read_text()
replacements = {
    '"Yoosee P2P (belum tersedia)"': '"Native P2P (gate: izin SDK dan kompatibilitas kamera belum terverifikasi)"',
    '"Auto (HLS saat P2P belum tersedia)"': '"Auto (HLS; P2P tetap terkunci)"',
    '"P2P belum tersedia • pilih HLS"': '"P2P terkunci • gunakan HLS"',
    '"P2P belum tersedia • menyiapkan HLS"': '"Auto • menyiapkan HLS"',
}
for old, new in replacements.items():
    if s.count(old) != 1:
        raise RuntimeError(f"P2P gate label anchor mismatch: {old}")
    s = s.replace(old, new, 1)
p.write_text(s)

checks = {
    "Launcher v3.9.9": "versionCode 54" in Path("launcher/app/build.gradle").read_text() and "versionName '3.9.9'" in Path("launcher/app/build.gradle").read_text(),
    "P2P capability gate remains closed": "Native P2P (gate:" in p.read_text() and '"p2p".equals(mode(p))' in p.read_text(),
    "Auto remains HLS": "Auto (HLS; P2P tetap terkunci)" in p.read_text(),
}
for label, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + label)
    if not ok:
        raise SystemExit(1)
print("PBS CleanYourTV Launcher v3.9.9/versionCode 54 applied; native P2P is not claimed.")
