from pathlib import Path

p = Path("app/build.gradle.kts")
s = p.read_text()
if s.count("versionCode = 73") != 1 or s.count('versionName = "1.0.43"') != 1:
    raise RuntimeError("Manager v1.0.43 baseline mismatch")
s = s.replace("versionCode = 73", "versionCode = 74", 1).replace('versionName = "1.0.43"', 'versionName = "1.0.44"', 1)
p.write_text(s)
s = p.read_text()
if "versionCode = 74" not in s or 'versionName = "1.0.44"' not in s:
    raise SystemExit("PBS CleanYourTV v1.0.44 Manager version check failed")
print("PASS: Manager v1.0.44/versionCode 74")
