from pathlib import Path

p = Path("app/build.gradle.kts")
s = p.read_text()
if s.count("versionCode = 72") != 1 or s.count('versionName = "1.0.42"') != 1:
    raise RuntimeError("Manager v1.0.43 version anchor mismatch")
p.write_text(s.replace("versionCode = 72", "versionCode = 73", 1)
              .replace('versionName = "1.0.42"', 'versionName = "1.0.43"', 1))
s = p.read_text()
if "versionCode = 73" not in s or 'versionName = "1.0.43"' not in s:
    raise SystemExit("PBS CleanYourTV v1.0.43 Manager version check failed")
print("PASS: Manager v1.0.43/versionCode 73")
print("PBS CleanYourTV v1.0.43 Manager version bump applied.")
