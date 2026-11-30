from pathlib import Path
import re

ROOT = Path(".")
JAVA = ROOT / "launcher/app/src/main/java/com/gathin/tvhome"
GRADLE = ROOT / "launcher/app/build.gradle"

def once(path, old, new, label):
    s = path.read_text()
    n = s.count(old)
    if n != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {n}")
    path.write_text(s.replace(old, new, 1))

# The Manager can now write the original media and its attribution receipt through
# the same allow-listed ThemeProvider used by v1.0.12.
p = JAVA / "ThemeFiles.java"
s = p.read_text()
old = '|| "adzan.mp3".equals(name) || "adzan_subuh.mp3".equals(name) ? name : null;'
new = '''|| "adzan.mp3".equals(name) || "adzan_subuh.mp3".equals(name)
                    || "adzan_source.txt".equals(name) || "adzan_subuh_source.txt".equals(name) ? name : null;'''
if '"adzan_source.txt".equals(name)' not in s:
    if s.count(old) != 1:
        raise RuntimeError("ThemeFiles adzan attribution allow-list anchor mismatch")
    s = s.replace(old, new, 1)
p.write_text(s)

# Receiver validation must accept current Google AI Studio AQ.* keys as well as
# legacy AIza* keys. The server-side Gemini test remains the authority.
p = JAVA / "PbsManagerSettings.java"
s = p.read_text()
old = 'incomingKey.matches("[A-Za-z0-9_-]{20,256}")'
new = 'incomingKey.matches("[A-Za-z0-9._-]{20,512}")'
if old in s:
    s = s.replace(old, new, 1)
elif new not in s:
    raise RuntimeError("PbsManagerSettings Gemini key validation anchor mismatch")
p.write_text(s)

# The launcher's own Gemini dialog has a second independent legacy validator.
p = JAVA / "GeminiSetup.java"
s = p.read_text()
old = 'key.matches("[A-Za-z0-9_-]{20,}")'
new = 'key.matches("[A-Za-z0-9._-]{20,512}")'
if old in s:
    s = s.replace(old, new, 1)
elif new not in s:
    raise RuntimeError("GeminiSetup key validation anchor mismatch")
s = s.replace('field.setHint("AIza…");', 'field.setHint("AQ.… atau AIza…");')
s = s.replace('4. Kembali ke sini, pilih Masukkan key, lalu tempel\\n\\n',
              '4. Kembali ke sini, pilih Masukkan key, lalu tempel (key dapat diawali AQ. atau AIza)\\n\\n')
p.write_text(s)

# Increment the embedded Launcher independently from the phone Manager.
p = GRADLE
s = p.read_text()
s, n1 = re.subn(r"versionCode\s+24\b", "versionCode 25", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.6\.9'", "versionName '3.7.0'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.13 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

checks = {
    "AQ.* accepted by Manager-to-Launcher receiver": '[A-Za-z0-9._-]{20,512}' in (JAVA / "PbsManagerSettings.java").read_text(),
    "AQ.* accepted by Launcher Gemini setup": '[A-Za-z0-9._-]{20,512}' in (JAVA / "GeminiSetup.java").read_text(),
    "Adzan attribution files allowed by ThemeProvider": all(x in (JAVA / "ThemeFiles.java").read_text() for x in ('"adzan_source.txt".equals(name)', '"adzan_subuh_source.txt".equals(name)')),
    "Launcher version 3.7.0 / code 25": "versionCode 25" in GRADLE.read_text() and "3.7.0" in GRADLE.read_text(),
}
for name, ok in checks.items():
    print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()):
    raise SystemExit(1)
print("PBS CleanYourTV v1.0.13 Launcher AQ-key and adzan attribution patch applied.")
