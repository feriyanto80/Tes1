from pathlib import Path

p = Path("app/build.gradle.kts")
s = p.read_text()
if s.count("versionCode = 71") != 1 or s.count('versionName = "1.0.41"') != 1:
    raise RuntimeError("Manager v1.0.42 version anchor mismatch")
p.write_text(s.replace("versionCode = 71", "versionCode = 72", 1)
              .replace('versionName = "1.0.41"', 'versionName = "1.0.42"', 1))
s = p.read_text()
if "versionCode = 72" not in s or 'versionName = "1.0.42"' not in s:
    raise SystemExit("PBS CleanYourTV v1.0.42 Manager version check failed")
print("PASS: Manager v1.0.42/versionCode 72")
print("PBS CleanYourTV v1.0.42 Manager version bump applied.")
