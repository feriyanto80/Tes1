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

# 1) Manager model + local vault.
p = F / "PbsTvSettings.kt"
edit(p,
'''    val showPrayer: Boolean = true,''',
'''    val showPrayer: Boolean = true,
    val prayerDisplayMode: String = "simple",''',
"add Simple/Detail prayer display mode to PBS settings model")

p = A / "PbsTvSettingsVault.kt"
edit(p,
'''            showPrayer = p.getBoolean("show_prayer", true),''',
'''            showPrayer = p.getBoolean("show_prayer", true),
            prayerDisplayMode = (p.getString("prayer_display_mode", "simple") ?: "simple")
                .takeIf { it == "simple" || it == "detail" } ?: "simple",''',
"read prayer display mode from Manager vault")
edit(p,
'''            .putBoolean("show_prayer", value.showPrayer)''',
'''            .putBoolean("show_prayer", value.showPrayer)
            .putString("prayer_display_mode", if (value.prayerDisplayMode == "detail") "detail" else "simple")''',
"persist prayer display mode in Manager vault")

# 2) Manager UI exposes exactly two modes in the existing PBS TV settings sheet.
p = F / "PbsTvSettingsSheet.kt"
edit(p,
'''                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan widget Sholat & Adzan", Modifier.weight(1f))
                        Switch(draft.showPrayer, { draft = draft.copy(showPrayer = it) })
                    }
                    OutlinedTextField(draft.prayerName,''',
'''                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan widget Sholat & Adzan", Modifier.weight(1f))
                        Switch(draft.showPrayer, { draft = draft.copy(showPrayer = it) })
                    }
                    Text("Tampilan widget adzan", style = MaterialTheme.typography.bodySmall)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(draft.prayerDisplayMode == "simple", {
                            draft = draft.copy(prayerDisplayMode = "simple")
                        }, label = { Text("Simple") })
                        FilterChip(draft.prayerDisplayMode == "detail", {
                            draft = draft.copy(prayerDisplayMode = "detail")
                        }, label = { Text("Detail + Hari Raya") })
                    }
                    Text("Detail menampilkan lima jadwal sholat serta countdown Ramadan, Idul Fitri, dan Idul Adha.",
                        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    OutlinedTextField(draft.prayerName,''',
"add Simple and Detail choices to Manager prayer settings")

# 3) Manager sync sends the setting and validates it against actual TV read-back.
p = A / "AppRoot.kt"
edit(p,
'''    require(settings.adzanMode in 0..3) { "Mode adzan tidak valid." }''',
'''    require(settings.adzanMode in 0..3) { "Mode adzan tidak valid." }
    require(settings.prayerDisplayMode == "simple" || settings.prayerDisplayMode == "detail") {
        "Mode tampilan widget sholat tidak valid."
    }''',
"validate Manager prayer display mode")
edit(p,
'''        .put("show_prayer", settings.showPrayer)
        .put("football_source", settings.footballSource)''',
'''        .put("show_prayer", settings.showPrayer)
        .put("prayer_display_mode", settings.prayerDisplayMode)
        .put("football_source", settings.footballSource)''',
"send prayer display mode in Manager-to-TV payload")
edit(p,
'''                        "widgets_per_row" to settings.widgetsPerRow.toString(),''',
'''                        "widgets_per_row" to settings.widgetsPerRow.toString(),
                        "prayer_display_mode" to settings.prayerDisplayMode,''',
"verify prayer display mode from actual TV state")
p.write_text(p.read_text())

# 4) Manager release version.
p = Path("app/build.gradle.kts")
s = p.read_text()
s, n1 = re.subn(r"versionCode\s*=\s*61\b", "versionCode = 62", s, count=1)
s, n2 = re.subn(r'versionName\s*=\s*"1\.0\.31"', 'versionName = "1.0.32"', s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager v1.0.32 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

checks = {
    "Manager model has Simple/Detail prayer mode": 'val prayerDisplayMode: String = "simple"' in (F / "PbsTvSettings.kt").read_text(),
    "Manager vault persists prayer display mode": "prayer_display_mode" in (A / "PbsTvSettingsVault.kt").read_text(),
    "Manager UI exposes both choices": all(x in (F / "PbsTvSettingsSheet.kt").read_text() for x in ("Detail + Hari Raya", 'prayerDisplayMode == "simple"', 'prayerDisplayMode == "detail"')),
    "Manager payload sends prayer display mode": '"prayer_display_mode", settings.prayerDisplayMode' in (A / "AppRoot.kt").read_text(),
    "Manager verifies actual TV mode read-back": '"prayer_display_mode" to settings.prayerDisplayMode' in (A / "AppRoot.kt").read_text(),
    "Manager v1.0.32": "versionCode = 62" in p.read_text() and 'versionName = "1.0.32"' in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.32 Manager patch checks failed")
print("PBS CleanYourTV v1.0.32 Manager Simple/Detail prayer display settings patch applied.")
