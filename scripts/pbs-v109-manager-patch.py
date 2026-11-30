from pathlib import Path

ROOT = Path(".")
FEATURE = ROOT / "feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher"
APP = ROOT / "app/src/main/kotlin/tv/cleanyour/app"

def once(path, old, new, label):
    text = path.read_text()
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(text.replace(old, new, 1))

# 1) Remove the separate Home row. Wallpaper Studio is opened from inside Look only.
p = FEATURE / "HomeScreen.kt"
s = p.read_text()
once(p, "    var wallpaperStudioOpen by rememberSaveable { mutableStateOf(false) }\n", "",
     "remove separate Wallpaper Studio state")
s = p.read_text()
once(p, '''            ListDivider()
            ListRow(stringResource(R.string.home_wallpaper_studio),
                subtitle = stringResource(R.string.home_wallpaper_studio_note),
                onClick = if (busy == null) ({ wallpaperStudioOpen = true }) else null)
''', "", "remove separate Wallpaper Studio Home row")
s = p.read_text()
once(p, '''    if (wallpaperStudioOpen) WallpaperStudioSheet(
        pixabayApiKey = pixabayApiKey,
        onSavePixabayApiKey = onSavePixabayApiKey,
        onApplyWallpaper = onApplyWallpaper,
        onDismiss = { wallpaperStudioOpen = false },
    )
''', "", "remove separate Wallpaper Studio dialog from Home")
s = p.read_text()
once(p, "    if (state.look != null && busy == null && !state.lookFailed) LookSheet(state, onIntent, photos)\n",
     '''    if (state.look != null && busy == null && !state.lookFailed) LookSheet(
        state, onIntent, photos, pixabayApiKey, onSavePixabayApiKey, onApplyWallpaper,
    )
''', "route wallpaper controls through Look")

# 2) Add Wallpaper and Live Wallpaper as an action inside the existing Look sheet footer.
p = FEATURE / "LookSheet.kt"
s = p.read_text()
imports = [
    "import androidx.compose.material3.Text\n",
    "import androidx.compose.material3.TextButton\n",
    "import androidx.compose.runtime.getValue\n",
    "import androidx.compose.runtime.mutableStateOf\n",
    "import androidx.compose.runtime.remember\n",
    "import androidx.compose.runtime.setValue\n",
    "import androidx.compose.ui.Alignment\n",
]
anchor = "import androidx.compose.foundation.layout.ColumnScope\n"
if anchor not in s:
    raise RuntimeError("LookSheet import anchor missing")
for imp in imports:
    if imp.strip() not in s:
        s = s.replace(anchor, anchor + imp, 1)
        anchor = anchor + imp
p.write_text(s)

s = p.read_text()
old = "internal fun LookSheet(state: HomeScreenState, onIntent: (HomeScreenIntent) -> Unit, photos: PhotoPicker? = null) {"
new = '''internal fun LookSheet(
    state: HomeScreenState,
    onIntent: (HomeScreenIntent) -> Unit,
    photos: PhotoPicker? = null,
    pixabayApiKey: String = "",
    onSavePixabayApiKey: (String, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "API key belum tersedia.") },
    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit =
        { _, _, _, done -> done(false, "Transfer wallpaper belum tersedia.") },
) {'''
once(p, old, new, "LookSheet callback contract")

s = p.read_text()
once(p, '''    val editor = state.lookEditor() ?: return
    LookEditorSheet(
''', '''    val editor = state.lookEditor() ?: return
    var wallpaperStudioOpen by remember { mutableStateOf(false) }
    LookEditorSheet(
''', "Look sheet wallpaper panel state")

s = p.read_text()
once(p, '''    LookEditorSheet(
        editor, onEdit = { onIntent(HomeScreenIntent.Look(it)) },
        onPhoto = { jpeg, dim -> onIntent(HomeScreenIntent.SetOwnPicture(jpeg, dim)) },
        onClose = { onIntent(HomeScreenIntent.CloseLook) },
        footer = { page -> LookFooter(editor, page, onIntent) },
''', '''    LookEditorSheet(
        editor, onEdit = { onIntent(HomeScreenIntent.Look(it)) },
        onPhoto = { jpeg, dim -> onIntent(HomeScreenIntent.SetOwnPicture(jpeg, dim)) },
        onClose = { onIntent(HomeScreenIntent.CloseLook) },
        footer = { page -> LookFooter(editor, page, onIntent) { wallpaperStudioOpen = true } },
''', "Look footer opens wallpaper gallery")

s = p.read_text()
once(p, '''        photos = photos, onUpdateHomeScreen = updateRoute(state, onIntent),
    )
}
''', '''        photos = photos, onUpdateHomeScreen = updateRoute(state, onIntent),
    )
    if (wallpaperStudioOpen) WallpaperStudioSheet(
        pixabayApiKey = pixabayApiKey,
        onSavePixabayApiKey = onSavePixabayApiKey,
        onApplyWallpaper = onApplyWallpaper,
        onDismiss = { wallpaperStudioOpen = false },
    )
}
''', "render wallpaper gallery from Look")

s = p.read_text()
old = '''private fun ColumnScope.LookFooter(editor: LookEditorState, page: LookPage, onIntent: (HomeScreenIntent) -> Unit) =
    LookSendFooter(editor, page, onPut = { onIntent(HomeScreenIntent.UseLook) }, onEdit = { onIntent(HomeScreenIntent.Look(it)) })
'''
new = '''private fun ColumnScope.LookFooter(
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
once(p, old, new, "Look footer wallpaper action")
p.write_text(s)

# 3) Use the same Launcher ThemeProvider used by the working Look transfer.
#    Stage through /data/local/tmp, write as the Launcher UID, then read back and verify SHA-256.
p = APP / "AppRoot.kt"
s = p.read_text()
extra_imports = [
    ("import tv.cleanyour.core.model.RawShell\nimport tv.cleanyour.core.model.ShellLine\n",
     "import tv.cleanyour.core.model.RemotePath\n"),
    ("import tv.cleanyour.core.session.ExecSpec\nimport tv.cleanyour.core.session.RetryClass\nimport tv.cleanyour.core.session.TvSession\n",
     "import kotlinx.coroutines.withContext\n"),
    ("import kotlinx.coroutines.delay\n", "import kotlinx.coroutines.withContext\n"),
]
for addition, anchor in extra_imports:
    if addition.strip().splitlines()[0] not in s:
        if anchor not in s:
            raise RuntimeError("AppRoot import anchor missing: " + anchor)
        s = s.replace(anchor, addition + anchor, 1)
p.write_text(s)

s = p.read_text()
old = '''                                val applied = runCatching {
                                    applyPbsWallpaper(graph, TvId(key.tvId), fileName, bytes, attribution)
                                }
                                done(applied.isSuccess, if (applied.isSuccess) "Wallpaper berhasil dikirim. Launcher akan menerapkannya otomatis."
                                    else "Gagal mengirim wallpaper: " + (applied.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
'''
new = '''                                val applied = runCatching {
                                    applyPbsWallpaper(graph, TvId(key.tvId), fileName, bytes, attribution)
                                }
                                done(applied.isSuccess, if (applied.isSuccess) {
                                    if (applied.getOrDefault(false)) "Wallpaper berhasil diterapkan dan dikonfirmasi Launcher."
                                    else "Transfer dan SHA-256 berhasil. Wallpaper menunggu Home Launcher aktif untuk diterapkan."
                                } else "Gagal mengirim wallpaper: " + (applied.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
'''
once(p, old, new, "accurate wallpaper apply confirmation")

s = p.read_text()
start = s.find("private suspend fun pushPbsWallpaperFile(")
if start < 0:
    raise RuntimeError("PBS wallpaper transfer helper not found at end of AppRoot")
helpers = r'''
@OptIn(RawShell::class)
private suspend fun writePbsWallpaperViaThemeProvider(
    graph: AppGraph,
    session: TvSession,
    fileName: String,
    bytes: ByteArray,
) {
    require(fileName.matches(Regex("^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$"))) { "Nama file tidak valid." }
    require(bytes.isNotEmpty()) { "File kosong." }
    val expected = pbsSha256(bytes)
    val stagePath = RemotePath(RemoteDir.TMP, listOf("pbs-stage-" + expected.take(16) + ".tmp"))
    val uri = "content://com.gathin.tvhome.theme/pbs-wallpapers/" + fileName
    try {
        val pushed = session.push(pbsBlob(graph, bytes), stagePath)
        if (pushed.bytes != bytes.size.toLong()) {
            throw IllegalStateException("Transfer staging tidak lengkap: " + pushed.bytes + "/" + bytes.size)
        }

        // Remove an older shell-owned file first. ThemeProvider then creates the replacement as Launcher UID.
        runCatching {
            session.exec(ShellLine("content delete --uri " + uri),
                ExecSpec(timeoutMs = 15000, idleTimeoutMs = 5000, stdoutCap = 2048, stderrCap = 2048,
                    retry = RetryClass.IDEMPOTENT_WRITE))
        }

        val writeCommand = "o=\$(content write --uri " + uri + " < " + stagePath.absolute +
            " 2>&1); r=\$?; rm -f " + stagePath.absolute +
            "; if [ \$r -ne 0 ] || [ -n \"\$o\" ]; then echo PBS_PROVIDER_WRITE_FAILED; exit 1; fi"
        val write = session.exec(ShellLine(writeCommand),
            ExecSpec(timeoutMs = 120000, idleTimeoutMs = 15000, stdoutCap = 4096, stderrCap = 4096,
                retry = RetryClass.IDEMPOTENT_WRITE))
        if (write.exit != 0 || write.stdout.contains("PBS_PROVIDER_WRITE_FAILED")) {
            throw IllegalStateException("ThemeProvider menolak penulisan " + fileName + ": " +
                (write.stdout + " " + write.stderr).trim().take(500))
        }

        val verify = session.exec(ShellLine("content read --uri " + uri + " | sha256sum"),
            ExecSpec(timeoutMs = 30000, idleTimeoutMs = 10000, stdoutCap = 4096, stderrCap = 4096,
                retry = RetryClass.IDEMPOTENT_READ))
        val actual = Regex("(?i)\\b([0-9a-f]{64})\\b").find(verify.stdout)?.groupValues?.get(1)?.lowercase()
        if (verify.exit != 0 || actual != expected) {
            throw IllegalStateException("Verifikasi SHA-256 ThemeProvider gagal untuk " + fileName +
                "; expected=" + expected + "; actual=" + (actual ?: "tidak terbaca"))
        }
    } finally {
        runCatching {
            session.exec(ShellLine("rm -f " + stagePath.absolute),
                ExecSpec(timeoutMs = 10000, idleTimeoutMs = 5000, stdoutCap = 1024, stderrCap = 1024,
                    retry = RetryClass.IDEMPOTENT_WRITE))
        }
    }
}

private fun pbsSha256(bytes: ByteArray): String =
    MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it.toInt() and 0xff) }

@OptIn(RawShell::class)
private suspend fun pushPbsWallpaperFile(graph: AppGraph, tvId: TvId, fileName: String, bytes: ByteArray) {
    require(fileName == "pbs-manager-pixabay-key.txt") { "Jenis file sinkronisasi tidak diizinkan." }
    require(bytes.size in 1..4096) { "API key melebihi batas ukuran." }
    val session = pbsTvSession(graph, tvId)
    val hold = session.hold()
    try {
        writePbsWallpaperViaThemeProvider(graph, session, fileName, bytes)
    } finally {
        hold.close()
    }
}

@OptIn(RawShell::class)
private suspend fun applyPbsWallpaper(
    graph: AppGraph,
    tvId: TvId,
    fileName: String,
    bytes: ByteArray,
    attribution: String,
): Boolean {
    require(fileName.matches(Regex("^pbs_[0-9]{10,16}\\.(jpg|jpeg|png|webp|mp4)$"))) { "Nama file wallpaper tidak valid." }
    require(bytes.isNotEmpty() && bytes.size <= 40 * 1024 * 1024) { "Ukuran file wallpaper tidak valid atau melebihi 40 MB." }
    require(attribution.length <= 2048) { "Informasi sumber terlalu panjang." }

    val session = pbsTvSession(graph, tvId)
    val hold = session.hold()
    try {
        writePbsWallpaperViaThemeProvider(graph, session, fileName, bytes)
        writePbsWallpaperViaThemeProvider(graph, session, fileName + ".license.txt",
            attribution.toByteArray(Charsets.UTF_8))

        // The marker is last: Launcher cannot select a partially transferred asset.
        val markerName = "pbs-manager-current.txt"
        writePbsWallpaperViaThemeProvider(graph, session, markerName, fileName.toByteArray(Charsets.UTF_8))
        val markerUri = "content://com.gathin.tvhome.theme/pbs-wallpapers/" + markerName

        // MainActivity consumes the marker and rebuilds Home while Home is foreground.
        for (attempt in 0 until 12) {
            delay(1000)
            val check = runCatching {
                session.exec(ShellLine("content read --uri " + markerUri),
                    ExecSpec(timeoutMs = 10000, idleTimeoutMs = 5000, stdoutCap = 1024, stderrCap = 1024,
                        retry = RetryClass.IDEMPOTENT_READ))
            }.getOrNull() ?: break
            if (check.exit != 0 || check.stdout.trim() != fileName) return true
        }
        return false
    } finally {
        hold.close()
    }
}
'''
s = s[:start] + helpers + "\n"
p.write_text(s)

# Keep the network user-agent aligned with the Manager release.
p = FEATURE / "WallpaperStudio.kt"
if p.is_file():
    s = p.read_text().replace("PBS-CleanYourTV-Manager/1.0.8", "PBS-CleanYourTV-Manager/1.0.9")
    s = s.replace('Text("Wallpaper Studio",', 'Text("Wallpaper & Live Wallpaper",')
    s = s.replace('TextButton(onClick = onDismiss) { Text("Tutup") }',
                  'TextButton(onClick = onDismiss) { Text("Kembali ke Look") }')
    p.write_text(s)

# Static source assertions; build workflow runs Gradle immediately after this patch.
home = (FEATURE / "HomeScreen.kt").read_text()
look = (FEATURE / "LookSheet.kt").read_text()
root = (APP / "AppRoot.kt").read_text()
checks = {
    "no separate Home wallpaper row": "home_wallpaper_studio" not in home and "wallpaperStudioOpen" not in home,
    "Look routes to wallpaper studio": "Wallpaper & Live Wallpaper" in look and "WallpaperStudioSheet" in look,
    "Look carries Pixabay key callbacks": "onSavePixabayApiKey" in look and "onApplyWallpaper" in look,
    "Manager uses ThemeProvider content URI": "content://com.gathin.tvhome.theme/pbs-wallpapers/" in root,
    "Manager verifies remote SHA-256": "content read --uri " in root and "SHA-256 ThemeProvider gagal" in root,
    "marker applied last": "pbs-manager-current.txt" in root,
}
for name, ok in checks.items():
    print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()):
    raise SystemExit(1)
