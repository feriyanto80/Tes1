from pathlib import Path

ROOT = Path(".")
FEATURE = ROOT / "feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher"
APP = ROOT / "app/src/main/kotlin/tv/cleanyour/app"
DESIGN = ROOT / "ui/design/src/main/kotlin/tv/cleanyour/ui/design/component"
STRINGS = ROOT / "ui/design/src/main/res/values/strings.xml"

def once(path, old, new, label):
    text = path.read_text()
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(text.replace(old, new, 1))

# 1) The two wallpaper choices belong to the Look editor's More options page,
#    not to the global Look footer.
p = DESIGN / "LookMorePage.kt"
s = p.read_text()
once(p,
'''internal fun ColumnScope.LookMorePage(state: LookEditorState, onEdit: (LookEdit) -> Unit, onAdvanced: () -> Unit,
    onUpdateHomeScreen: (() -> Unit)? = null) {''',
'''internal fun ColumnScope.LookMorePage(
    state: LookEditorState,
    onEdit: (LookEdit) -> Unit,
    onAdvanced: () -> Unit,
    onUpdateHomeScreen: (() -> Unit)? = null,
    onWallpaper: (() -> Unit)? = null,
    onLiveWallpaper: (() -> Unit)? = null,
    onManageApiKey: (() -> Unit)? = null,
) {''',
"LookMorePage callback contract")

s = p.read_text()
once(p,
'''    // "Use {style}'s own settings": an outlined button that names what it does, with the count.
''',
'''    // PBS: image, live video and the one-time API key are managed from More options.
    if (onWallpaper != null || onLiveWallpaper != null || onManageApiKey != null) {
        LookSection(stringResource(R.string.cyt_look_wallpaper_section))
        ListGroup {
            if (onWallpaper != null) {
                ListRow(stringResource(R.string.cyt_look_wallpaper_item),
                    subtitle = stringResource(R.string.cyt_look_wallpaper_desc), onClick = onWallpaper)
                ListDivider()
            }
            if (onLiveWallpaper != null) {
                ListRow(stringResource(R.string.cyt_look_live_wallpaper_item),
                    subtitle = stringResource(R.string.cyt_look_live_wallpaper_desc), onClick = onLiveWallpaper)
                ListDivider()
            }
            if (onManageApiKey != null) {
                ListRow(stringResource(R.string.cyt_look_pixabay_key_item),
                    subtitle = stringResource(R.string.cyt_look_pixabay_key_desc), onClick = onManageApiKey)
            }
        }
    }

    // "Use {style}'s own settings": an outlined button that names what it does, with the count.
''',
"insert wallpaper choices under More options")

# 2) Carry optional More options actions through the shared Look editor.
p = DESIGN / "LookEditor.kt"
s = p.read_text()
once(p,
'''    asksBeforeLeaving: Boolean = true,
    photoAfter: String? = null,
) {
    val nav = rememberLookEditorNav()
''',
'''    asksBeforeLeaving: Boolean = true,
    photoAfter: String? = null,
    onWallpaper: (() -> Unit)? = null,
    onLiveWallpaper: (() -> Unit)? = null,
    onManageApiKey: (() -> Unit)? = null,
) {
    val nav = rememberLookEditorNav()
''',
"LookEditorSheet callback parameters")

s = p.read_text()
once(p,
'''        LookEditor(state, onEdit, onPhoto, onClose, footer, photos, pictures, onUpdateHomeScreen, nav = nav, asksBeforeLeaving = asksBeforeLeaving,
            photoAfter = photoAfter)
''',
'''        LookEditor(state, onEdit, onPhoto, onClose, footer, photos, pictures, onUpdateHomeScreen, nav = nav, asksBeforeLeaving = asksBeforeLeaving,
            photoAfter = photoAfter, onWallpaper = onWallpaper, onLiveWallpaper = onLiveWallpaper, onManageApiKey = onManageApiKey)
''',
"pass More options callbacks to LookEditor")

s = p.read_text()
once(p,
'''    asksBeforeLeaving: Boolean = true,
    photoAfter: String? = null,
) {
    val unsent by rememberUpdatedState''',
'''    asksBeforeLeaving: Boolean = true,
    photoAfter: String? = null,
    onWallpaper: (() -> Unit)? = null,
    onLiveWallpaper: (() -> Unit)? = null,
    onManageApiKey: (() -> Unit)? = null,
) {
    val unsent by rememberUpdatedState''',
"LookEditor callback parameters")

s = p.read_text()
once(p,
'''                            LookPage.MORE -> LookMorePage(state, edit, onAdvanced = { nav.open(LookPage.ADVANCED) }, onUpdateHomeScreen = onUpdateHomeScreen)
''',
'''                            LookPage.MORE -> LookMorePage(
                                state, edit,
                                onAdvanced = { nav.open(LookPage.ADVANCED) },
                                onUpdateHomeScreen = onUpdateHomeScreen,
                                onWallpaper = onWallpaper,
                                onLiveWallpaper = onLiveWallpaper,
                                onManageApiKey = onManageApiKey,
                            )
''',
"wire More options callbacks")

# 3) User-facing labels in the existing design resource bundle.
s = STRINGS.read_text()
anchor = '    <string name="cyt_look_more_picture">Picture</string>'
if "cyt_look_wallpaper_section" not in s:
    if s.count(anchor) != 1:
        raise RuntimeError("Look wallpaper string resource anchor missing")
    addition = '''    <string name="cyt_look_wallpaper_section">Wallpaper</string>
    <string name="cyt_look_wallpaper_item">Wallpaper</string>
    <string name="cyt_look_wallpaper_desc">Choose an image and preview it before sending it to the TV.</string>
    <string name="cyt_look_live_wallpaper_item">Live Wallpaper</string>
    <string name="cyt_look_live_wallpaper_desc">Choose a video and set it as the TV Home background.</string>
    <string name="cyt_look_pixabay_key_item">Pixabay API Key</string>
    <string name="cyt_look_pixabay_key_desc">Save once in Manager; reuse it for Live Wallpaper searches.</string>
'''
    STRINGS.write_text(s.replace(anchor, addition + anchor, 1))

# 4) Look sheet: remove the global footer action. Launch the selected gallery from More options.
p = FEATURE / "LookSheet.kt"
s = p.read_text()
once(p,
'''    onSavePixabayApiKey: (String, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "API key belum tersedia.") },
    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit =
''',
'''    onSavePixabayApiKey: (String, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "API key belum tersedia.") },
    onSyncPixabayApiKey: ((Boolean, String) -> Unit) -> Unit = { done -> done(false, "Sinkronisasi API key belum tersedia.") },
    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit =
''',
"LookSheet sync callback")

once(p,
'''    var wallpaperStudioOpen by remember { mutableStateOf(false) }
''',
'''    var wallpaperStudioTab by remember { mutableStateOf<Int?>(null) }
    var apiKeyEditorOpen by remember { mutableStateOf(false) }
''',
"Look sheet gallery and key dialog state")

once(p,
'''        footer = { page -> LookFooter(editor, page, onIntent) { wallpaperStudioOpen = true } },
        photos = photos, onUpdateHomeScreen = updateRoute(state, onIntent),
''',
'''        footer = { page -> LookFooter(editor, page, onIntent) },
        photos = photos, onUpdateHomeScreen = updateRoute(state, onIntent),
        onWallpaper = { wallpaperStudioTab = 0 },
        onLiveWallpaper = { wallpaperStudioTab = 1 },
        onManageApiKey = { apiKeyEditorOpen = true },
''',
"Look editor More options actions")

once(p,
'''    if (wallpaperStudioOpen) WallpaperStudioSheet(
        pixabayApiKey = pixabayApiKey,
        onSavePixabayApiKey = onSavePixabayApiKey,
        onApplyWallpaper = onApplyWallpaper,
        onDismiss = { wallpaperStudioOpen = false },
    )
''',
'''    wallpaperStudioTab?.let { selectedTab ->
        WallpaperStudioSheet(
            pixabayApiKey = pixabayApiKey,
            initialTab = selectedTab,
            onManageApiKey = { apiKeyEditorOpen = true },
            onApplyWallpaper = onApplyWallpaper,
            onDismiss = { wallpaperStudioTab = null },
        )
    }
    if (apiKeyEditorOpen) PixabayKeyDialog(
        pixabayApiKey = pixabayApiKey,
        onSavePixabayApiKey = onSavePixabayApiKey,
        onSyncPixabayApiKey = onSyncPixabayApiKey,
        onDismiss = { apiKeyEditorOpen = false },
    )
''',
"render gallery and Manager API key dialog")

# Restore the original Look footer: Wallpaper actions no longer appear under Undo changes.
p = FEATURE / "LookSheet.kt"
s = p.read_text()
old_footer = '''private fun ColumnScope.LookFooter(
    editor: LookEditorState,
    page: LookPage,
    onIntent: (HomeScreenIntent) -> Unit,
    onOpenWallpaper: (() -> Unit)? = null,
) {
    LookSendFooter(editor, page, onPut = { onIntent(HomeScreenIntent.UseLook) },
        onEdit = { onIntent(HomeScreenIntent.Look(it)) })
    onOpenWallpaper?.let { open ->
        TextButton(onClick = open, modifier = Modifier.align(Alignment.CenterHorizontally)) {
            Text("Wallpaper & Live Wallpaper")
        }
    }
}
'''
new_footer = '''private fun ColumnScope.LookFooter(editor: LookEditorState, page: LookPage, onIntent: (HomeScreenIntent) -> Unit) =
    LookSendFooter(editor, page, onPut = { onIntent(HomeScreenIntent.UseLook) }, onEdit = { onIntent(HomeScreenIntent.Look(it)) })
'''
once(p, old_footer, new_footer, "remove wallpaper action from Look footer")

# 5) HomeScreen routes the persistent Manager key and explicit sync action to LookSheet.
p = FEATURE / "HomeScreen.kt"
s = p.read_text()
once(p,
'''    onSavePixabayApiKey: (String, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Sinkronisasi API key belum tersedia.") },
    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit = { _, _, _, done -> done(false, "Transfer wallpaper belum tersedia.") },
''',
'''    onSavePixabayApiKey: (String, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Simpan API key di Manager belum tersedia.") },
    onSyncPixabayApiKey: ((Boolean, String) -> Unit) -> Unit = { done -> done(false, "Sinkronisasi API key belum tersedia.") },
    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit = { _, _, _, done -> done(false, "Transfer wallpaper belum tersedia.") },
''',
"HomeScreen sync callback parameter")

once(p,
'''    if (state.look != null && busy == null && !state.lookFailed) LookSheet(
        state, onIntent, photos, pixabayApiKey, onSavePixabayApiKey, onApplyWallpaper,
    )
''',
'''    if (state.look != null && busy == null && !state.lookFailed) LookSheet(
        state, onIntent, photos, pixabayApiKey, onSavePixabayApiKey, onSyncPixabayApiKey, onApplyWallpaper,
    )
''',
"pass sync callback into LookSheet")

# 6) Separate durable Manager storage from TV sync. A TV sync failure must never lose the saved key.
p = APP / "PixabayKeyVault.kt"
s = p.read_text()
s = s.replace('''            prefs.edit().remove(VALUE).apply()
            return
''','''            if (!prefs.edit().remove(VALUE).commit()) {
                throw IllegalStateException("Gagal menghapus API key dari penyimpanan Manager.")
            }
            return
''')
old = '        prefs.edit().putString(VALUE, Base64.encodeToString(packed, Base64.NO_WRAP)).apply()'
new = '''        if (!prefs.edit().putString(VALUE, Base64.encodeToString(packed, Base64.NO_WRAP)).commit()) {
            throw IllegalStateException("Gagal menyimpan API key ke penyimpanan Manager.")
        }'''
if s.count(old) != 1:
    raise RuntimeError("PixabayKeyVault durable write anchor missing")
s = s.replace(old, new, 1)
s = s.replace('''    }.getOrDefault("")
''','''    }.onFailure { android.util.Log.w("PBSKeyVault", "Could not decrypt the saved Pixabay key", it) }
        .getOrDefault("")
''',1)
p.write_text(s)

p = APP / "AppRoot.kt"
s = p.read_text()

def replace_once_text(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    return source.replace(old, new, 1)

# The earlier v1.0.8 script had a stale local string write after calling its file helper.
# Recreate the AppRoot state and callbacks directly from the pinned upstream source here.
s = replace_once_text(
    s,
    '''    val scope = rememberCoroutineScope()

    // 0.4.6 (REPORTING-PROPOSAL 2.2): a card's "Report a problem"''',
    '''    val scope = rememberCoroutineScope()
    var pixabayApiKey by remember(context) { mutableStateOf(PixabayKeyVault.read(context)) }

    // 0.4.6 (REPORTING-PROPOSAL 2.2): a card's "Report a problem"''',
    "AppRoot persistent Manager API key state",
)

home_old = '''                    }, onOpenUrl = { url -> scope.launch { onManageEffect(ManageEffect.OpenUrl(url)) } })
                }'''
home_new = '''                    }, onOpenUrl = { url -> scope.launch { onManageEffect(ManageEffect.OpenUrl(url)) } },
                        pixabayApiKey = pixabayApiKey,
                        onSavePixabayApiKey = { value, done ->
                            val normalized = value.trim()
                            scope.launch {
                                val saved = runCatching {
                                    require(normalized.length >= 8 && !normalized.contains(" ")) { "API key tidak valid." }
                                    withContext(Dispatchers.IO) { PixabayKeyVault.write(context, normalized) }
                                }
                                if (saved.isSuccess) pixabayApiKey = normalized
                                done(saved.isSuccess, if (saved.isSuccess) "API key tersimpan terenkripsi di Manager. Tidak perlu dimasukkan ulang."
                                    else "Gagal menyimpan API key di Manager: " + (saved.exceptionOrNull()?.message ?: "penyimpanan tidak tersedia"))
                            }
                        },
                        onSyncPixabayApiKey = { done ->
                            scope.launch {
                                val normalized = pixabayApiKey.trim()
                                val synced = runCatching {
                                    require(normalized.isNotBlank()) { "Simpan API key di Manager terlebih dahulu." }
                                    pushPbsWallpaperFile(graph, TvId(key.tvId), "pbs-manager-pixabay-key.txt",
                                        normalized.toByteArray(Charsets.UTF_8))
                                }
                                done(synced.isSuccess, if (synced.isSuccess) "API key berhasil disinkronkan dan diverifikasi di TV."
                                    else "API key tetap tersimpan di Manager. Sinkronisasi TV gagal: " + (synced.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
                            }
                        },
                        onApplyWallpaper = { bytes, fileName, attribution, done ->
                            scope.launch {
                                val applied = runCatching {
                                    applyPbsWallpaper(graph, TvId(key.tvId), fileName, bytes, attribution)
                                }
                                when {
                                    applied.isFailure -> done(false, "Gagal mengirim wallpaper: " + (applied.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
                                    applied.getOrDefault(false) -> done(true, "Wallpaper berhasil diterapkan dan dikonfirmasi Launcher.")
                                    else -> done(false, "File berhasil dikirim dan diverifikasi, tetapi Launcher belum mengonfirmasi penerapan. Pastikan Home Launcher sedang aktif.")
                                }
                            }
                        })
                }'''
s = replace_once_text(s, home_old, home_new, "AppRoot HomeScreen Manager callbacks")
p.write_text(s)

# Ensure the Home route really receives both callbacks (not the fallback 'not available' lambdas).
app = p.read_text()
home_call = app[app.find("HomeScreen(state"):app.find("HomeScreen(state")+5000]
if "onSavePixabayApiKey =" not in home_call or "onSyncPixabayApiKey =" not in home_call or "onApplyWallpaper =" not in home_call:
    raise RuntimeError("HomeScreen Manager callback wiring is incomplete; refusing to build")
if "pushPbsWallpaperFile(graph, TvId(key.tvId)" not in home_call:
    raise RuntimeError("TV API key sync does not use the paired TV session")

# 7) Wallpaper gallery consumes the saved Manager key. It no longer asks for the key on every open.
p = FEATURE / "WallpaperStudio.kt"
s = p.read_text()
once(p,
'''internal fun WallpaperStudioSheet(
    pixabayApiKey: String,
    onSavePixabayApiKey: (String, (Boolean, String) -> Unit) -> Unit,
    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit,
    onDismiss: () -> Unit,
) {''',
'''internal fun WallpaperStudioSheet(
    pixabayApiKey: String,
    initialTab: Int = 0,
    onManageApiKey: () -> Unit,
    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit,
    onDismiss: () -> Unit,
) {''',
"gallery uses saved Manager key")

once(p,
'''    var apiKey by remember(pixabayApiKey) { mutableStateOf(pixabayApiKey) }
    var query by remember { mutableStateOf("nature") }
    var tab by remember { mutableIntStateOf(0) }
''',
'''    var query by remember { mutableStateOf("nature") }
    var tab by remember(initialTab) { mutableIntStateOf(initialTab.coerceIn(0, 1)) }
''',
"remove gallery-local API key and select requested tab")

once(p,
'''                        Text("Wallpaper & Live Wallpaper", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text("Kelola dari HP, terapkan ke TV melalui koneksi ADB.", style = MaterialTheme.typography.bodySmall)
                    }
                    TextButton(onClick = onDismiss) { Text("Kembali ke Look") }
''',
'''                        Text(if (tab == 0) "Wallpaper" else "Live Wallpaper",
                            style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text("Pilih thumbnail, lihat preview, lalu Put it on the TV.", style = MaterialTheme.typography.bodySmall)
                    }
                    TextButton(onClick = onManageApiKey) { Text("Kelola API Key") }
                    TextButton(onClick = onDismiss) { Text("Kembali") }
''',
"gallery header and Manager key access")

old = '''                OutlinedTextField(
                    value = apiKey,
                    onValueChange = { apiKey = it },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    visualTransformation = PasswordVisualTransformation(),
                    label = { Text("Pixabay API key") },
                    supportingText = { Text("Key disimpan terenkripsi di Manager dan disinkronkan ke Launcher.") },
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        enabled = !busy && !applying,
                        onClick = {
                            onSavePixabayApiKey(apiKey.trim()) { ok, message ->
                                status = message
                            }
                        },
                    ) { Text("Simpan & Sync ke TV") }
                    TextButton(
                        enabled = !busy && !applying && apiKey.trim().length >= 8,
                        onClick = {
                            scope.launch {
                                busy = true
                                status = "Menguji koneksi Pixabay..."
                                try {
                                    val found = withContext(Dispatchers.IO) { pixabayVideoSearch(apiKey.trim(), "ocean") }
                                    tab = 1
                                    query = "ocean"
                                    results = found
                                    status = "Koneksi Pixabay berhasil. Hasil video: " + found.size
                                } catch (e: Exception) {
                                    status = "Pixabay gagal: " + (e.message ?: e.javaClass.simpleName)
                                } finally {
                                    busy = false
                                }
                            }
                        },
                    ) { Text("Test API") }
                }
'''
new = '''                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Column(Modifier.weight(1f)) {
                        Text(if (pixabayApiKey.isNotBlank()) "Pixabay API key tersimpan di Manager"
                            else "Pixabay API key belum diatur")
                        Text("Key dikelola sekali di Manager dan digunakan kembali untuk pencarian Live Wallpaper.",
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    TextButton(onClick = onManageApiKey) { Text("Kelola") }
                }
'''
once(p, old, new, "remove repeat API entry from gallery")
s = p.read_text()
s = s.replace("apiKey.trim()", "pixabayApiKey.trim()")
s = s.replace("apiKey.isBlank()", "pixabayApiKey.isBlank()")
s = s.replace('''if (tab == 1 && pixabayApiKey.isBlank()) "Masukkan API key Pixabay untuk mencari Live Wallpaper."''',
              '''if (tab == 1 && pixabayApiKey.isBlank()) "Atur Pixabay API Key sekali melalui More options > Pixabay API Key."''')
s = s.replace(''') { Text(if (applying) "Mengirim..." else "Unduh & Terapkan ke TV") }''',
              ''') { Text(if (applying) "Mengirim..." else "Put it on the TV") }''')
p.write_text(s)

# 8) A dedicated Manager dialog saves the key once; TV sync can be retried independently.
dialog = r'''
@Composable
internal fun PixabayKeyDialog(
    pixabayApiKey: String,
    onSavePixabayApiKey: (String, (Boolean, String) -> Unit) -> Unit,
    onSyncPixabayApiKey: ((Boolean, String) -> Unit) -> Unit,
    onDismiss: () -> Unit,
) {
    var value by remember(pixabayApiKey) { mutableStateOf(pixabayApiKey) }
    var busy by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("") }

    AlertDialog(
        onDismissRequest = { if (!busy) onDismiss() },
        title = { Text("Pixabay API Key — Manager") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    value = value,
                    onValueChange = { value = it },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    visualTransformation = PasswordVisualTransformation(),
                    label = { Text("Pixabay API key") },
                    supportingText = { Text("Disimpan terenkripsi di Manager. Tidak perlu dimasukkan setiap membuka Wallpaper.") },
                )
                if (status.isNotBlank()) Text(status, style = MaterialTheme.typography.bodySmall)
                if (pixabayApiKey.isNotBlank()) Text("Status: API key sudah tersimpan di Manager.",
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary)
            }
        },
        confirmButton = {
            TextButton(enabled = !busy && value.trim().length >= 8 && !value.contains(" "),
                onClick = {
                    busy = true
                    status = "Menyimpan API key di Manager..."
                    onSavePixabayApiKey(value.trim()) { ok, message ->
                        busy = false
                        status = message
                        if (ok) value = value.trim()
                    }
                }) { Text(if (busy) "Menyimpan..." else "Simpan di Manager") }
        },
        dismissButton = {
            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                TextButton(enabled = !busy && pixabayApiKey.isNotBlank(), onClick = {
                    busy = true
                    status = "Menyinkronkan API key ke TV..."
                    onSyncPixabayApiKey { ok, message ->
                        busy = false
                        status = message
                    }
                }) { Text("Sync ke TV") }
                TextButton(enabled = !busy, onClick = onDismiss) { Text("Tutup") }
            }
        },
    )
}
'''
p = FEATURE / "WallpaperStudio.kt"
s = p.read_text()
if "internal fun PixabayKeyDialog(" in s:
    raise RuntimeError("PixabayKeyDialog already exists unexpectedly")
p.write_text(s.rstrip() + "\n\n" + dialog + "\n")

# Ensure the More options rows are present in the final LookMorePage source.
# This final idempotent check is deliberately performed after all other file edits.
more_path = DESIGN / "LookMorePage.kt"
more_text = more_path.read_text()
more_marker = '    // "Use {style}\'s own settings": an outlined button that names what it does, with the count.'
if "cyt_look_wallpaper_item" not in more_text:
    if more_text.count(more_marker) != 1:
        raise RuntimeError("Cannot locate LookMorePage insertion point for wallpaper rows")
    rows = '''    // PBS: image, live video and the one-time API key are managed from More options.
    if (onWallpaper != null || onLiveWallpaper != null || onManageApiKey != null) {
        LookSection(stringResource(R.string.cyt_look_wallpaper_section))
        ListGroup {
            if (onWallpaper != null) {
                ListRow(stringResource(R.string.cyt_look_wallpaper_item),
                    subtitle = stringResource(R.string.cyt_look_wallpaper_desc), onClick = onWallpaper)
                ListDivider()
            }
            if (onLiveWallpaper != null) {
                ListRow(stringResource(R.string.cyt_look_live_wallpaper_item),
                    subtitle = stringResource(R.string.cyt_look_live_wallpaper_desc), onClick = onLiveWallpaper)
                ListDivider()
            }
            if (onManageApiKey != null) {
                ListRow(stringResource(R.string.cyt_look_pixabay_key_item),
                    subtitle = stringResource(R.string.cyt_look_pixabay_key_desc), onClick = onManageApiKey)
            }
        }
    }

'''
    more_path.write_text(more_text.replace(more_marker, rows + more_marker, 1))
more_text = more_path.read_text()
if not all(x in more_text for x in ("onWallpaper: (() -> Unit)?", "onLiveWallpaper: (() -> Unit)?",
                                     "cyt_look_wallpaper_item", "cyt_look_live_wallpaper_item",
                                     "cyt_look_pixabay_key_item")):
    raise RuntimeError("LookMorePage final source is missing one or more wallpaper/API-key rows")

# 9) Static release gates. Fail the build if the UI reintroduces the old footer or asks for a key per gallery.
look = (FEATURE / "LookSheet.kt").read_text()
more = (DESIGN / "LookMorePage.kt").read_text()
editor = (DESIGN / "LookEditor.kt").read_text()
gallery = (FEATURE / "WallpaperStudio.kt").read_text()
vault = (APP / "PixabayKeyVault.kt").read_text()
checks = {
    "Wallpaper and Live Wallpaper are rows under More options": "cyt_look_wallpaper_item" in more and "cyt_look_live_wallpaper_item" in more,
    "Pixabay API Key is managed from More options": "cyt_look_pixabay_key_item" in more,
    "No wallpaper action remains in Look footer": "onOpenWallpaper" not in look and "wallpaperStudioOpen = true" not in look,
    "LookEditor routes More options actions": "onLiveWallpaper = onLiveWallpaper" in editor,
    "Gallery uses the Manager's saved API key": "pixabayApiKey.trim()" in gallery and "var apiKey by remember" not in gallery,
    "Gallery offers Put it on the TV": "Put it on the TV" in gallery,
    "API key is committed to persistent Manager storage": ".commit())" in vault,
    "TV sync callback is explicitly wired": "onSyncPixabayApiKey =" in app,
    "Wallpaper apply requires Launcher confirmation": "Launcher belum mengonfirmasi penerapan" in app,
}
for name, ok in checks.items():
    print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()):
    raise SystemExit(1)
