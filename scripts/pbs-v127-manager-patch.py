from pathlib import Path
import re

p = Path("app/build.gradle.kts")
s = p.read_text()
s, n1 = re.subn(r"versionCode\s*=\s*56\b", "versionCode = 57", s, count=1)
s, n2 = re.subn(r'versionName\s*=\s*"1\.0\.26"', 'versionName = "1.0.27"', s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager v1.0.27 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

look = Path("ui/design/src/main/kotlin/tv/cleanyour/ui/design/component/LookMainPage.kt")
text = look.read_text()
old = "Dashboard tetap terlihat saat daftar aplikasi digulir. Dock aplikasi berada di bagian bawah layar."
new = "Dashboard tetap terlihat saat daftar aplikasi digulir. Dock dan susunan aplikasi mengikuti tampilan asli CleanYourTV."
if text.count(old) != 1:
    raise RuntimeError(f"Manager dock guidance anchor mismatch: {text.count(old)}")
look.write_text(text.replace(old, new, 1))

checks = {
    "Manager retains verified widget row setting": "widgets_per_row" in Path("app/src/main/kotlin/tv/cleanyour/app/PbsTvSettingsVault.kt").read_text(),
    "Manager still sends and verifies widget row count": '"widgets_per_row"' in Path("app/src/main/kotlin/tv/cleanyour/app/AppRoot.kt").read_text(),
    "Widgets in a Row remains below Apps in a Row": text.index("AppsInARow(state, onEdit)") < text.index("WidgetsInARow(widgetColumns"),
    "Manager describes restored stock dock": new in look.read_text(),
    "Manager version 1.0.27": "versionCode = 57" in p.read_text() and 'versionName = "1.0.27"' in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.27 Manager checks failed")
