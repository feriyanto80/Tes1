from pathlib import Path
import re

p = Path("app/build.gradle.kts")
s = p.read_text()
s, n1 = re.subn(r"versionCode\\s*=\\s*63\\b", "versionCode = 64", s, count=1)
s, n2 = re.subn(r'versionName\\s*=\\s*"1\\.0\\.33"', 'versionName = "1.0.34"', s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager v1.0.34 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)
assert "versionCode = 64" in s and 'versionName = "1.0.34"' in s
print("PBS CleanYourTV Manager version 1.0.34 / code 64 applied.")
