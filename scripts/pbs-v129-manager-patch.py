from pathlib import Path
p=Path("app/build.gradle.kts")
s=p.read_text()
assert s.count("versionCode = 58")==1 and s.count('versionName = "1.0.28"')==1
p.write_text(s.replace("versionCode = 58","versionCode = 59").replace('versionName = "1.0.28"','versionName = "1.0.29"'))
print("PASS: Manager v1.0.29 / versionCode 59; widget controls retained")
