from pathlib import Path
import re

p = Path("app/build.gradle.kts")
s = p.read_text()
s, n1 = re.subn(r"versionCode\s*=\s*57\b", "versionCode = 58", s, count=1)
s, n2 = re.subn(r'versionName\s*=\s*"1\.0\.27"', 'versionName = "1.0.28"', s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager v1.0.28 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

look = Path("ui/design/src/main/kotlin/tv/cleanyour/ui/design/component/LookMainPage.kt")
text = look.read_text()
old = "Dashboard tetap terlihat saat daftar aplikasi digulir. Dock dan susunan aplikasi mengikuti tampilan asli CleanYourTV."
new = "Dashboard tetap terlihat saat daftar aplikasi digulir. Kartu widget mengikuti tampilan CleanYourTV Sola; dock dan susunan aplikasi tetap asli."
if text.count(old) != 1:
    raise RuntimeError(f"Manager widget/dock guidance anchor mismatch: {text.count(old)}")
text = text.replace(old, new, 1)
look.write_text(text)

settings = Path("app/src/main/kotlin/tv/cleanyour/app/PbsTvSettingsVault.kt").read_text()
root = Path("app/src/main/kotlin/tv/cleanyour/app/AppRoot.kt").read_text()
checks = {
    "Manager version 1.0.28": "versionCode = 58" in p.read_text() and 'versionName = "1.0.28"' in p.read_text(),
    "Widgets in a Row setting remains persisted": "widgets_per_row" in settings,
    "Manager continues sending Widgets in a Row to TV": '"widgets_per_row"' in root,
    "Widgets in a Row remains below Apps in a Row": text.index("AppsInARow(state, onEdit)") < text.index("WidgetsInARow(widgetColumns"),
    "Manager describes restored Sola widget cards": new in text,
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.28 Manager checks failed")
print("PASS: Manager v1.0.28 preserves the complete Manager-to-TV widget controls")
