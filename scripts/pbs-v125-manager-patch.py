from pathlib import Path
import re

p = Path("app/build.gradle.kts")
s = p.read_text()
s, n1 = re.subn(r"versionCode\s*=\s*54\b", "versionCode = 55", s, count=1)
s, n2 = re.subn(r'versionName\s*=\s*"1\.0\.24"', 'versionName = "1.0.25"', s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager v1.0.25 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

from pathlib import Path
A = Path("app/src/main/kotlin/tv/cleanyour/app")
F = Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
D = Path("ui/design/src/main/kotlin/tv/cleanyour/ui/design/component")
checks = {
    "Manager keeps widget row count in settings vault": "widgets_per_row" in (A / "PbsTvSettingsVault.kt").read_text(),
    "Manager sends and verifies widget row count": '"widgets_per_row"' in (A / "AppRoot.kt").read_text(),
    "Widgets in a Row stays below Apps in a Row": (D / "LookMainPage.kt").read_text().index("AppsInARow(state, onEdit)") < (D / "LookMainPage.kt").read_text().index("WidgetsInARow(widgetColumns"),
    "Manager offers five bounded widget columns": all(x in (D / "LookMainPage.kt").read_text() for x in ("(1..5)", "Widgets in a Row", "Maksimum 5 widget")),
    "Manager applies selected row count through verified sync": all(x in (F / "LookSheet.kt").read_text() for x in ("pbsTvSettings.widgetsPerRow", "onSavePbsTvSettings", "Tersimpan dan diverifikasi di TV.")),
    "Manager 1.0.25": "versionCode = 55" in p.read_text() and 'versionName = "1.0.25"' in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.25 Manager patch checks failed")
