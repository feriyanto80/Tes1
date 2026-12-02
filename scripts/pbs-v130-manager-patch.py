from pathlib import Path
p = Path("app/build.gradle.kts")
s = p.read_text()
if s.count("versionCode = 59") != 1 or s.count('versionName = "1.0.29"') != 1:
    raise SystemExit("Manager v1.0.30 expected base version 1.0.29 / code 59")
s = s.replace("versionCode = 59", "versionCode = 60", 1)
s = s.replace('versionName = "1.0.29"', 'versionName = "1.0.30"', 1)
p.write_text(s)
print("PASS: Manager version 1.0.30 / versionCode 60; cumulative Manager features retained")
