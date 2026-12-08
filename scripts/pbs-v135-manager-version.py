from pathlib import Path
import re

p = Path("app/build.gradle.kts")
s = p.read_text()
s, n1 = re.subn(r"versionCode\s*=\s*64\b", "versionCode = 65", s, count=1)
s, n2 = re.subn(r'versionName\s*=\s*"1\.0\.34"', 'versionName = "1.0.35"', s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager v1.0.35 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)
assert "versionCode = 65" in s and 'versionName = "1.0.35"' in s
print("PBS CleanYourTV Manager v1.0.35 / versionCode 65 applied.")
