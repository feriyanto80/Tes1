from pathlib import Path
import re

F = Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
A = Path("app/src/main/kotlin/tv/cleanyour/app")

def edit(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

# 1) Manager model and local settings vault.
p = F / "PbsTvSettings.kt"
edit(p,
'''    val showCalendar: Boolean = true,''',
'''    val showCalendar: Boolean = true,
    val showNetflix: Boolean = true,
    val calendarDisplayMode: String = "detail",''',
"add Netflix visibility and calendar mode to Manager model")

p = A / "PbsTvSettingsVault.kt"
edit(p,
'''            showCalendar = p.getBoolean("show_calendar", true),''',
'''            showCalendar = p.getBoolean("show_calendar", true),
            showNetflix = p.getBoolean("show_netflix", true),
            calendarDisplayMode = (p.getString("calendar_display_mode", "detail") ?: "detail")
                .takeIf { it == "simple" || it == "detail" } ?: "detail",''',
"read Netflix and calendar settings from Manager vault")
edit(p,
'''            .putBoolean("show_calendar", value.showCalendar)''',
'''            .putBoolean("show_calendar", value.showCalendar)
            .putBoolean("show_netflix", value.showNetflix)
            .putString("calendar_display_mode", if (value.calendarDisplayMode == "simple") "simple" else "detail")''',
"persist Netflix and calendar settings in Manager vault")

# 2) Manager UI: calendar mode and Netflix visibility under WIDGET HOME.
p = F / "PbsTvSettingsSheet.kt"
edit(p,
'''                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan kalender", Modifier.weight(1f))
                        Switch(draft.showCalendar, { draft = draft.copy(showCalendar = it) })
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan cuaca hari ini", Modifier.weight(1f))''',
'''                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan kalender", Modifier.weight(1f))
                        Switch(draft.showCalendar, { draft = draft.copy(showCalendar = it) })
                    }
                    Text("Mode kalender", style = MaterialTheme.typography.bodySmall)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(draft.calendarDisplayMode == "simple", {
                            draft = draft.copy(calendarDisplayMode = "simple")
                        }, label = { Text("Simple") })
                        FilterChip(draft.calendarDisplayMode == "detail", {
                            draft = draft.copy(calendarDisplayMode = "detail")
                        }, label = { Text("Detail") })
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan Netflix Top 10 Indonesia", Modifier.weight(1f))
                        Switch(draft.showNetflix, { draft = draft.copy(showNetflix = it) })
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan cuaca hari ini", Modifier.weight(1f))''',
"add Manager calendar mode and Netflix switch")

# 3) Manager-to-TV payload and read-back validation.
p = A / "AppRoot.kt"
edit(p,
'''    require(settings.prayerDisplayMode == "simple" || settings.prayerDisplayMode == "detail") {
        "Mode tampilan widget sholat tidak valid."
    }''',
'''    require(settings.prayerDisplayMode == "simple" || settings.prayerDisplayMode == "detail") {
        "Mode tampilan widget sholat tidak valid."
    }
    require(settings.calendarDisplayMode == "simple" || settings.calendarDisplayMode == "detail") {
        "Mode kalender tidak valid."
    }''',
"validate Manager calendar display mode")
edit(p,
'''        .put("show_calendar",settings.showCalendar)
        .put("show_netflix",settings.showNetflix)
        .put("calendar_display_mode",settings.calendarDisplayMode)
        .put("show_weather",settings.showWeather)''',
'''        .put("show_calendar", settings.showCalendar)
        .put("show_netflix", settings.showNetflix)
        .put("calendar_display_mode", settings.calendarDisplayMode)
        .put("show_weather", settings.showWeather)''',
"send Netflix and calendar settings to TV")
edit(p,
'''                        "widgets_per_row" to settings.widgetsPerRow.toString(),''',
'''                        "widgets_per_row" to settings.widgetsPerRow.toString(),
                        "show_netflix" to settings.showNetflix.toString(),
                        "calendar_display_mode" to settings.calendarDisplayMode,''',
"verify Netflix and calendar settings from TV read-back")

# 4) Manager release version.
p = Path("app/build.gradle.kts")
s = p.read_text()
s, n1 = re.subn(r"versionCode\\s*=\\s*62\\b", "versionCode = 63", s, count=1)
s, n2 = re.subn(r'versionName\\s*=\\s*"1\\.0\\.32"', 'versionName = "1.0.33"', s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager v1.0.33 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

sheet = (F / "PbsTvSettingsSheet.kt").read_text()
model = (F / "PbsTvSettings.kt").read_text()
vault = (A / "PbsTvSettingsVault.kt").read_text()
root = (A / "AppRoot.kt").read_text()
checks = {
    "Manager model includes Netflix and calendar mode": all(x in model for x in ('val showNetflix: Boolean = true', 'val calendarDisplayMode: String = "detail"')),
    "Manager vault reads and persists both settings": all(x in vault for x in ("show_netflix", "calendar_display_mode")),
    "Manager UI exposes Simple and Detail calendar": all(x in sheet for x in ('draft.calendarDisplayMode == "simple"', 'draft.calendarDisplayMode == "detail"', 'Text("Simple")', 'Text("Detail")')),
    "Manager UI exposes Netflix ON/OFF": "draft.showNetflix" in sheet and "Tampilkan Netflix Top 10 Indonesia" in sheet,
    "Manager sends both settings to TV": all(x in root for x in ('"show_netflix",settings.showNetflix', '"calendar_display_mode",settings.calendarDisplayMode')),
    "Manager verifies actual TV read-back": all(x in root for x in ('"show_netflix" to settings.showNetflix.toString()', '"calendar_display_mode" to settings.calendarDisplayMode')),
    "Manager v1.0.33": "versionCode = 63" in p.read_text() and 'versionName = "1.0.33"' in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.33 Manager patch checks failed")
print("PBS CleanYourTV v1.0.33 Manager Netflix and Dual Calendar controls patch applied.")
