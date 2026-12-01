from pathlib import Path
import re

F = Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
A = Path("app/src/main/kotlin/tv/cleanyour/app")
D = Path("ui/design/src/main/kotlin/tv/cleanyour/ui/design/component")

def edit(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

# ---------------------------------------------------------------------------
# 1. Persist the new Manager setting and include it in the authenticated TV sync.
# ---------------------------------------------------------------------------
p = F / "PbsTvSettings.kt"
edit(p,
'''    val showResourceCenter: Boolean = false,''',
'''    val showResourceCenter: Boolean = false,
    val widgetsPerRow: Int = 3,''',
"add widgetsPerRow to settings model")

p = A / "PbsTvSettingsVault.kt"
edit(p,
'''            showResourceCenter = p.getBoolean("show_resource_center", false),''',
'''            showResourceCenter = p.getBoolean("show_resource_center", false),
            widgetsPerRow = p.getInt("widgets_per_row", 3).coerceIn(1, 5),''',
"read widgetsPerRow from Manager vault")
edit(p,
'''            .putBoolean("show_resource_center", value.showResourceCenter)''',
'''            .putBoolean("show_resource_center", value.showResourceCenter)
            .putInt("widgets_per_row", value.widgetsPerRow.coerceIn(1, 5))''',
"persist widgetsPerRow in Manager vault")

p = A / "AppRoot.kt"
edit(p,
'''        .put("show_resource_center",settings.showResourceCenter)
        .put("sofa_widget",settings.sofaWidget.trim())''',
'''        .put("show_resource_center",settings.showResourceCenter)
        .put("widgets_per_row",settings.widgetsPerRow.coerceIn(1, 5))
        .put("sofa_widget",settings.sofaWidget.trim())''',
"send widgetsPerRow in Manager-to-TV payload")
edit(p,
'''                    require(settings.footballSource in setOf("fotmob","gemini","api-football","auto","sofascore","footballdata"))''',
'''                    require(settings.footballSource in setOf("fotmob","gemini","api-football","auto","sofascore","footballdata"))
                    require(settings.widgetsPerRow in 1..5) { "Widgets in a Row harus bernilai 1 sampai 5." }''',
"validate widgetsPerRow before sync")
edit(p,
'''                        "show_resource_center" to settings.showResourceCenter.toString(),''',
'''                        "show_resource_center" to settings.showResourceCenter.toString(),
                        "widgets_per_row" to settings.widgetsPerRow.toString(),''',
"verify widget row count from actual TV state")

# ---------------------------------------------------------------------------
# 2. Add Widgets in a Row directly below Apps in a Row in the Manager Look page.
#    This control is optional so Setup's generic Look editor remains unchanged.
# ---------------------------------------------------------------------------
p = D / "LookMainPage.kt"
edit(p,
'''    onUpdateHomeScreen: (() -> Unit)?,
) {''',
'''    onUpdateHomeScreen: (() -> Unit)?,
    widgetColumns: Int? = null,
    onWidgetColumnsChange: ((Int) -> Unit)? = null,
    widgetColumnsBusy: Boolean = false,
    widgetColumnsStatus: String = "",
) {''',
"LookMainPage widget row parameters")
edit(p,
'''    AppsInARow(state, onEdit)

    // Home screen 3.0: every app in one row, under Apps in a row, with its note while it is on.''',
'''    AppsInARow(state, onEdit)
    if (widgetColumns != null && onWidgetColumnsChange != null) {
        WidgetsInARow(widgetColumns, widgetColumnsBusy, widgetColumnsStatus, onWidgetColumnsChange)
    }

    // Home screen 3.0: every app in one row, under Apps in a row, with its note while it is on.''',
"place Widgets in a Row directly below Apps in a Row")

anchor = '''// Spec 11.3: the first line always (the 4 line at 4), the 8 line at 8, then at most one of: All'''
widgets_ui = r'''// PBS Home dashboard: the number of widget cards arranged horizontally before wrapping.
@Composable
private fun ColumnScope.WidgetsInARow(
    count: Int,
    busy: Boolean,
    status: String,
    onChange: (Int) -> Unit,
) {
    val title = "Widgets in a Row"
    LookSection(title)
    val selected = count.coerceIn(1, 5)
    val options = (1..5).map { n ->
        SegmentOption(n.toString(), n.toString(), "$n widget per baris")
    }
    SegmentedChoice(options, selected.toString(), { option ->
        if (!busy) option.key.toIntOrNull()?.takeIf { it in 1..5 }?.let(onChange)
    }, groupLabel = title)
    Row(
        Modifier.fillMaxWidth().padding(start = 8.dp, end = 8.dp, top = 6.dp).clearAndSetSemantics {},
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text("1 widget", color = CytTheme.colors.textSecondary, style = CytTheme.type.bodySmall)
        Text("5 widget", color = CytTheme.colors.textSecondary, style = CytTheme.type.bodySmall)
    }
    LookBody(
        "Atur jumlah kartu widget dalam satu baris. Maksimum 5 widget per baris.",
        Modifier.padding(start = 4.dp, end = 4.dp, top = 10.dp),
    )
    when {
        busy -> LookBody("Menyimpan dan menyinkronkan pengaturan ke TV…")
        status.isNotBlank() -> LookBody(status)
    }
}

'''
if p.read_text().count(anchor) != 1:
    raise RuntimeError("Widgets in a Row UI helper insertion anchor mismatch")
p.write_text(p.read_text().replace(anchor, widgets_ui + anchor, 1))

# Pass the optional control through both generic LookEditor entry points.
p = D / "LookEditor.kt"
edit(p,
'''    onManageGeminiApiKey: (() -> Unit)? = null,
) {''',
'''    onManageGeminiApiKey: (() -> Unit)? = null,
    widgetColumns: Int? = null,
    onWidgetColumnsChange: ((Int) -> Unit)? = null,
    widgetColumnsBusy: Boolean = false,
    widgetColumnsStatus: String = "",
) {''',
"LookEditorSheet widget row parameters", count=1)
edit(p,
'''            onManagePbsTvSettings = onManagePbsTvSettings, onManageGeminiApiKey = onManageGeminiApiKey)
''',
'''            onManagePbsTvSettings = onManagePbsTvSettings, onManageGeminiApiKey = onManageGeminiApiKey,
            widgetColumns = widgetColumns, onWidgetColumnsChange = onWidgetColumnsChange,
            widgetColumnsBusy = widgetColumnsBusy, widgetColumnsStatus = widgetColumnsStatus)
''',
"forward widget row settings into LookEditor")
edit(p,
'''    onManageGeminiApiKey: (() -> Unit)? = null,
) {
    val unsent by rememberUpdatedState''',
'''    onManageGeminiApiKey: (() -> Unit)? = null,
    widgetColumns: Int? = null,
    onWidgetColumnsChange: ((Int) -> Unit)? = null,
    widgetColumnsBusy: Boolean = false,
    widgetColumnsStatus: String = "",
) {
    val unsent by rememberUpdatedState''',
"LookEditor widget row parameters", count=1)
edit(p,
'''                                onPick = photos?.let { p -> { p.pick { picked = it } } }, pictures = pictures, onUpdateHomeScreen = onUpdateHomeScreen,
                            )''',
'''                                onPick = photos?.let { p -> { p.pick { picked = it } } }, pictures = pictures, onUpdateHomeScreen = onUpdateHomeScreen,
                                widgetColumns = widgetColumns, onWidgetColumnsChange = onWidgetColumnsChange,
                                widgetColumnsBusy = widgetColumnsBusy, widgetColumnsStatus = widgetColumnsStatus,
                            )''',
"render widget row control in Look main page")

# The Manager's Look sheet saves the count immediately through the existing
# verified PBS settings sync; generic Setup Look sheets do not expose the control.
p = F / "LookSheet.kt"
edit(p,
'''    var pbsTvSettingsOpen by remember { mutableStateOf(false) }
    var geminiApiKeyOpen by remember { mutableStateOf(false) }''',
'''    var pbsTvSettingsOpen by remember { mutableStateOf(false) }
    var geminiApiKeyOpen by remember { mutableStateOf(false) }
    var widgetRowsBusy by remember { mutableStateOf(false) }
    var widgetRowsStatus by remember { mutableStateOf("") }''',
"Look sheet widget row save state")
edit(p,
'''        onManageGeminiApiKey = { geminiApiKeyOpen = true },
    )''',
'''        onManageGeminiApiKey = { geminiApiKeyOpen = true },
        widgetColumns = pbsTvSettings.widgetsPerRow,
        widgetColumnsBusy = widgetRowsBusy,
        widgetColumnsStatus = widgetRowsStatus,
        onWidgetColumnsChange = { count ->
            if (!widgetRowsBusy && count in 1..5) {
                widgetRowsBusy = true
                widgetRowsStatus = "Menyimpan dan menyinkronkan ke TV…"
                onSavePbsTvSettings(pbsTvSettings.copy(widgetsPerRow = count)) { ok, message ->
                    widgetRowsBusy = false
                    widgetRowsStatus = if (ok) "Tersimpan dan diverifikasi di TV." else message
                }
            }
        },
    )''',
"wire Widgets in a Row to verified PBS TV sync")

# ---------------------------------------------------------------------------
# 3. Manager release version and source-level regression checks.
# ---------------------------------------------------------------------------
p = Path("app/build.gradle.kts")
s = p.read_text()
s, n1 = re.subn(r"versionCode\s*=\s*53\b", "versionCode = 54", s, count=1)
s, n2 = re.subn(r'versionName\s*=\s*"1\.0\.23"', 'versionName = "1.0.24"', s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager v1.0.24 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

checks = {
    "Manager persists widgets_per_row in encrypted-independent settings vault": "widgets_per_row" in (A / "PbsTvSettingsVault.kt").read_text(),
    "Manager sends and verifies widgets_per_row": all(x in (A / "AppRoot.kt").read_text() for x in ('"widgets_per_row"', "settings.widgetsPerRow")),
    "Widgets in a Row appears after Apps in a Row": (D / "LookMainPage.kt").read_text().index("AppsInARow(state, onEdit)") < (D / "LookMainPage.kt").read_text().index("WidgetsInARow(widgetColumns"),
    "Manager offers exactly 1..5 widget columns": all(x in (D / "LookMainPage.kt").read_text() for x in ("(1..5)", "Widgets in a Row", "Maksimum 5 widget")),
    "LookEditor forwards widget row settings": all(x in (D / "LookEditor.kt").read_text() for x in ("widgetColumns = widgetColumns", "widgetColumnsBusy = widgetColumnsBusy")),
    "Manager Look sheet syncs widget row selection": all(x in (F / "LookSheet.kt").read_text() for x in ("pbsTvSettings.widgetsPerRow", "onSavePbsTvSettings", "Tersimpan dan diverifikasi di TV.")),
    "Manager 1.0.24": "versionCode = 54" in p.read_text() and 'versionName = "1.0.24"' in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.24 Manager patch checks failed")
