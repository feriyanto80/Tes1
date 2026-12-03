from pathlib import Path
p=Path("app/build.gradle.kts")
s=p.read_text()
assert s.count("versionCode = 60")==1 and s.count('versionName = "1.0.30"')==1
p.write_text(s.replace("versionCode = 60","versionCode = 61").replace('versionName = "1.0.30"','versionName = "1.0.31"'))
print("PASS: Manager v1.0.31 / versionCode 61; existing settings retained")
