from pathlib import Path
import re

p = Path("app/build.gradle.kts")
s = p.read_text()
s, n1 = re.subn(r"versionCode\s*=\s*55\b", "versionCode = 56", s, count=1)
s, n2 = re.subn(r'versionName\s*=\s*"1\.0\.25"', 'versionName = "1.0.26"', s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager v1.0.26 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

from pathlib import Path
D = Path("ui/design/src/main/kotlin/tv/cleanyour/ui/design/component")
look = D / "LookMainPage.kt"
text = look.read_text()
anchor = '''    LookBody(
        "Atur jumlah kartu widget dalam satu baris. Maksimum 5 widget per baris.",
        Modifier.padding(start = 4.dp, end = 4.dp, top = 10.dp),
    )'''
replacement = anchor + '''
    LookBody(
        "Dashboard tetap terlihat saat daftar aplikasi digulir. Dock aplikasi berada di bagian bawah layar.",
        Modifier.padding(start = 4.dp, end = 4.dp, top = 8.dp),
    )'''
if text.count(anchor) != 1:
    raise RuntimeError(f"Manager dashboard guidance anchor mismatch: {text.count(anchor)}")
look.write_text(text.replace(anchor, replacement, 1))

checks = {
    "Manager retains the verified widgets-per-row setting": "widgets_per_row" in Path("app/src/main/kotlin/tv/cleanyour/app/PbsTvSettingsVault.kt").read_text(),
    "Manager sends and verifies widget row count": '"widgets_per_row"' in Path("app/src/main/kotlin/tv/cleanyour/app/AppRoot.kt").read_text(),
    "Widgets in a Row remains below Apps in a Row": look.read_text().index("AppsInARow(state, onEdit)") < look.read_text().index("WidgetsInARow(widgetColumns"),
    "Manager explains persistent dashboard and fixed dock": "Dashboard tetap terlihat saat daftar aplikasi digulir" in look.read_text(),
    "Manager version 1.0.26": "versionCode = 56" in p.read_text() and 'versionName = "1.0.26"' in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.26 Manager checks failed")
