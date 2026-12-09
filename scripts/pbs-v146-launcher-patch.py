from pathlib import Path

J = Path("launcher/app/src/main/java/com/gathin/tvhome")

def edit(path, old, new, label):
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

# Long-lived Yoosee credentials are now stored only in Manager and the
# authenticated PBS HTTPS backend, never in the TV Launcher.
vault = J / "PbsYooseeP2pVault.java"
if vault.exists():
    vault.unlink()

p = J / "PbsManagerSettings.java"
s = p.read_text()
validation = '''        String p2pUsername = null;
        String p2pPassword = null;
        boolean clearP2pCredentials = j.optBoolean("clear_p2p_credentials", false);
        if (j.has("p2p_username") || j.has("p2p_password")) {
            if (!j.has("p2p_username") || !j.has("p2p_password") || clearP2pCredentials)
                throw new IllegalArgumentException("Kredensial Yoosee P2P tidak lengkap.");
            p2pUsername = j.optString("p2p_username", "").trim();
            p2pPassword = j.optString("p2p_password", "");
            if (p2pUsername.isEmpty() || p2pUsername.length() > 120
                    || p2pPassword.isEmpty() || p2pPassword.length() > 256
                    || p2pUsername.matches(".*[\\\\x00-\\\\x1f\\\\x7f].*")
                    || p2pPassword.matches(".*[\\\\x00-\\\\x1f\\\\x7f].*"))
                throw new IllegalArgumentException("Kredensial Yoosee P2P tidak valid.");
        }

'''
if s.count(validation) != 1:
    raise RuntimeError("Launcher P2P receiver validation block mismatch")
s = s.replace(validation, "", 1)
commit = '''        if (clearP2pCredentials) {
            PbsYooseeP2pVault.clear(context);
        } else if (p2pUsername != null) {
            PbsYooseeP2pVault.save(context, p2pUsername, p2pPassword);
        }
'''
if s.count(commit) != 1:
    raise RuntimeError("Launcher P2P receiver commit block mismatch")
s = s.replace(commit, "", 1)
p.write_text(s)

p = J / "PbsCctv.java"
s = p.read_text()
old_menu = '''        String p2pAccount = PbsYooseeP2pVault.hasCredentials(a.getApplicationContext()) ? "Akun Yoosee P2P: tersimpan" : "Akun Yoosee P2P: belum diatur";
        String[] options={"Login akun viewer PBS CCTV (HLS)","Pilih kamera dari PBS CCTV","Metode koneksi","Kualitas SD / HD","Auto preview: "+(p.getBoolean(AUTO,false)?"ON":"OFF"),"Auto reconnect: "+(p.getBoolean(RETRY,true)?"ON":"OFF"),"Logout sesi CCTV",p2pAccount};'''
new_menu = '''        String[] options={"Login akun viewer PBS CCTV (HLS)","Pilih kamera dari PBS CCTV","Metode koneksi","Kualitas SD / HD","Auto preview: "+(p.getBoolean(AUTO,false)?"ON":"OFF"),"Auto reconnect: "+(p.getBoolean(RETRY,true)?"ON":"OFF"),"Logout sesi CCTV","Yoosee Native P2P dikelola di Manager"};'''
edit(p, old_menu, new_menu, "remove TV-side Yoosee vault menu")
edit(p,
'''            if(i==7){error(a,PbsYooseeP2pVault.hasCredentials(a.getApplicationContext()) ? "Akun Yoosee P2P tersimpan terpisah dari akun viewer HLS. Native playback masih menunggu SDK resmi dan uji first-frame." : "Akun Yoosee P2P belum diatur. Masukkan username dan password Yoosee dari Manager > Pengaturan TV > P2P.");return;}''',
'''            if(i==7){error(a,"Login dan daftar kamera Yoosee dikelola melalui Manager. Native Live di TV tetap terkunci sampai SDK resmi, metadata kamera, dan first-frame terverifikasi.");return;}''',
"Manager-owned P2P menu message")
edit(p,
'''if("p2p".equals(m)){status.setText(PbsYooseeP2pVault.hasCredentials(activity) ? "P2P terkunci • akun Yoosee tersimpan" : "P2P terkunci • atur akun Yoosee di Manager");return;}''',
'''if("p2p".equals(m)){status.setText("P2P terkunci • login Yoosee dikelola di Manager; Native SDK belum terverifikasi");return;}''',
"remove TV-side P2P vault reference")
if "PbsYooseeP2pVault" in p.read_text():
    raise RuntimeError("Launcher still references removed P2P vault")
if "p2p_username" in (J / "PbsManagerSettings.java").read_text() or "p2p_password" in (J / "PbsManagerSettings.java").read_text():
    raise RuntimeError("Launcher receiver still accepts Yoosee password from ADB")

p = Path("launcher/app/build.gradle")
s = p.read_text()
if s.count("versionCode 55") != 1 or s.count("versionName '3.10.0'") != 1:
    raise RuntimeError("Launcher v3.10.0 baseline mismatch")
p.write_text(s.replace("versionCode 55", "versionCode 56", 1)
              .replace("versionName '3.10.0'", "versionName '3.10.1'", 1))

receiver = (J / "PbsManagerSettings.java").read_text()
cctv = (J / "PbsCctv.java").read_text()
checks = {
    "TV no longer stores Yoosee P2P credentials": not (J / "PbsYooseeP2pVault.java").exists() and "PbsYooseeP2pVault" not in receiver + cctv,
    "TV receiver retains HLS viewer credential bridge": "PbsCctvVault.saveCredentials(context, cctvUsername, cctvPassword)" in receiver,
    "TV displays Manager-owned P2P status": "Yoosee Native P2P dikelola di Manager" in cctv,
    "Native P2P remains fail-closed": "P2P terkunci" in cctv,
    "Launcher version 3.10.1/code 56": "versionCode 56" in p.read_text() and "versionName '3.10.1'" in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS v1.0.46 Launcher credential isolation checks failed")
print("PBS CleanYourTV Launcher 3.10.1: no Yoosee password storage or ADB transfer; HLS remains separate.")
