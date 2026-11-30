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

# 1) Each Look > More options entry opens its own gallery. The image gallery
#    must not contain a video tab, and neither gallery may expose API-key controls.
p = FEATURE / "WallpaperStudio.kt"
s = p.read_text()
once(p,
'''internal fun WallpaperStudioSheet(
    pixabayApiKey: String,
    initialTab: Int = 0,
    onManageApiKey: () -> Unit,
    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit,
    onDismiss: () -> Unit,
) {''',
'''internal fun WallpaperStudioSheet(
    pixabayApiKey: String,
    initialTab: Int = 0,
    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit,
    onDismiss: () -> Unit,
) {''',
"gallery no longer accepts API-key manager action")

s = p.read_text()
once(p,
'''    var query by remember { mutableStateOf("nature") }
    var tab by remember(initialTab) { mutableIntStateOf(initialTab.coerceIn(0, 1)) }
''',
'''    var query by remember { mutableStateOf("nature") }
    val tab = initialTab.coerceIn(0, 1)
''',
"gallery tab is fixed by the selected Look menu")

once(p,
'''                        Text(if (tab == 0) "Wallpaper" else "Live Wallpaper",
                            style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text("Pilih thumbnail, lihat preview, lalu Put it on the TV.", style = MaterialTheme.typography.bodySmall)
                    }
                    TextButton(onClick = onManageApiKey) { Text("Kelola API Key") }
                    TextButton(onClick = onDismiss) { Text("Kembali") }
''',
'''                        Text(if (tab == 0) "Wallpaper" else "Live Wallpaper",
                            style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text(
                            if (tab == 0) "Pilih gambar, lihat preview, lalu Put it on the TV."
                            else "Pilih video, lihat preview, lalu Put it on the TV.",
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                    TextButton(onClick = onDismiss) { Text("Kembali") }
''',
"gallery header contains no API-key action")

api_status = '''                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Column(Modifier.weight(1f)) {
                        Text(if (pixabayApiKey.isNotBlank()) "Pixabay API key tersimpan di Manager"
                            else "Pixabay API key belum diatur")
                        Text("Key dikelola sekali di Manager dan digunakan kembali untuk pencarian Live Wallpaper.",
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    TextButton(onClick = onManageApiKey) { Text("Kelola") }
                }
'''
once(p, api_status, "", "remove API-key status row from both galleries")

tabs = '''                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = tab == 0, onClick = { tab = 0 }, label = { Text("Wallpaper gambar") })
                    FilterChip(selected = tab == 1, onClick = { tab = 1 }, label = { Text("Live video") })
                }
'''
once(p, tabs, "", "remove cross-gallery tabs")

s = p.read_text()
once(p,
'''                        label = { Text("Cari wallpaper") },
''',
'''                        label = { Text(if (tab == 0) "Cari wallpaper" else "Cari Live Wallpaper") },
''',
"search label follows the dedicated gallery")

once(p,
'''                        enabled = !busy && !applying && query.isNotBlank(),
                        onClick = {
''',
'''                        enabled = !busy && !applying && query.isNotBlank() &&
                            (tab == 0 || pixabayApiKey.isNotBlank()),
                        onClick = {
''',
"disable video search until Manager key is configured")

once(p,
'''                            if (tab == 1 && pixabayApiKey.isBlank()) "Atur Pixabay API Key sekali melalui More options > Pixabay API Key."
                            else "Cari gambar atau video untuk menampilkan thumbnail.",
''',
'''                            when {
                                tab == 1 && pixabayApiKey.isBlank() ->
                                    "Atur Pixabay API Key melalui Look > More options > Pixabay API Key."
                                tab == 0 -> "Cari gambar untuk menampilkan thumbnail."
                                else -> "Cari video untuk menampilkan thumbnail."
                            },
''',
"gallery empty state reflects the selected menu")

# 2) Select a Pixabay rendition that fits the Manager's bounded transfer size.
#    Medium videos larger than 40 MB fall back to small/tiny instead of failing
#    only after the user has opened the preview and pressed Put it on the TV.
s = p.read_text()
once(p,
'''        val medium = videos.optJSONObject("medium") ?: videos.optJSONObject("small") ?: continue
        val small = videos.optJSONObject("small") ?: videos.optJSONObject("tiny") ?: medium
        val asset = medium.optString("url", "")
        val thumb = small.optString("thumbnail", small.optString("url", ""))
        val preview = small.optString("url", asset)
''',
'''        val medium = videos.optJSONObject("medium")
        val small = videos.optJSONObject("small") ?: videos.optJSONObject("tiny")
        val maxVideoBytes = 40L * 1024 * 1024
        val selected = when {
            medium != null && (medium.optLong("size", 0L) <= 0L || medium.optLong("size", 0L) <= maxVideoBytes) -> medium
            small != null && (small.optLong("size", 0L) <= 0L || small.optLong("size", 0L) <= maxVideoBytes) -> small
            else -> continue
        }
        val asset = selected.optString("url", "")
        val thumb = selected.optString("thumbnail", small?.optString("thumbnail", "") ?: "")
        val preview = small?.optString("url", asset) ?: asset
''',
"Pixabay selects a bounded MP4 rendition")

# Validate actual response type and MP4 container signature; do not transfer an HTML
# error page or an incomplete CDN response as a .mp4 wallpaper.
p = FEATURE / "WallpaperStudio.kt"
s = p.read_text()
old_download = '''private fun downloadWallpaper(url: String, video: Boolean): ByteArray {
    require(url.startsWith("https://")) { "URL file bukan HTTPS." }
    val limit = if (video) 40L * 1024 * 1024 else 24L * 1024 * 1024
    val connection = URL(url).openConnection() as HttpURLConnection
    connection.connectTimeout = 15000
    connection.readTimeout = 30000
    connection.instanceFollowRedirects = true
    connection.setRequestProperty("User-Agent", "PBS-CleanYourTV-Manager/1.0.8")
    try {
        val code = connection.responseCode
        if (code !in 200..299) throw IllegalStateException("HTTP " + code)
        if (connection.contentLengthLong > limit) throw IllegalStateException("File melebihi batas " + (limit / 1024 / 1024) + " MB.")
        val output = ByteArrayOutputStream()
        connection.inputStream.use { input ->
            val buffer = ByteArray(32768)
            while (true) {
                val n = input.read(buffer)
                if (n < 0) break
                output.write(buffer, 0, n)
            }
        }
        val bytes = output.toByteArray()
        if (bytes.isEmpty()) throw IllegalStateException("File kosong.")
        if (!video) {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
            if (bounds.outWidth <= 0 || bounds.outHeight <= 0) throw IllegalStateException("File bukan gambar yang valid.")
        } else if (bytes.size < 100 * 1024) {
            throw IllegalStateException("Video terlalu kecil atau tidak lengkap.")
        }
        return bytes
    } finally {
        connection.disconnect()
    }
}
'''
# The v1.0.8 source enforces the limit while streaming; patch that function
# conservatively without weakening the existing bounded read.
if old_download in s:
    new_download = old_download.replace(
        '''        if (code !in 200..299) throw IllegalStateException("HTTP " + code)
        if (connection.contentLengthLong > limit)''',
        '''        if (code !in 200..299) throw IllegalStateException("HTTP " + code)
        val contentType = (connection.contentType ?: "").lowercase()
        if (video && contentType.isNotBlank() && !contentType.contains("video/") &&
            !contentType.contains("application/octet-stream") && !contentType.contains("application/mp4")) {
            throw IllegalStateException("Sumber tidak mengirim Content-Type video yang valid: " + contentType)
        }
        if (connection.contentLengthLong > limit)'''
    ).replace(
        '''                if (n < 0) break
                output.write(buffer, 0, n)''',
        '''                if (n < 0) break
                if (output.size().toLong() + n > limit) {
                    throw IllegalStateException("File melebihi batas unduhan.")
                }
                output.write(buffer, 0, n)'''
    ).replace(
        '''        } else if (bytes.size < 100 * 1024) {
            throw IllegalStateException("Video terlalu kecil atau tidak lengkap.")
        }''',
        '''        } else {
            if (bytes.size < 100 * 1024) {
                throw IllegalStateException("Video terlalu kecil atau tidak lengkap.")
            }
            val brand = String(bytes.copyOfRange(4, 8), StandardCharsets.US_ASCII)
            if (brand != "ftyp") throw IllegalStateException("Respons unduhan bukan kontainer MP4 yang valid.")
        }'''
    )
    once(p, old_download, new_download, "bounded download validates MP4 content")
else:
    raise RuntimeError("Expected v1.0.8 downloadWallpaper implementation not found")

# 3) Remove the API-key dialog callback from the gallery call. The dedicated
#    Pixabay API Key row in Look > More options remains the only entry point.
p = FEATURE / "LookSheet.kt"
s = p.read_text()
once(p,
'''            initialTab = selectedTab,
            onManageApiKey = { apiKeyEditorOpen = true },
            onApplyWallpaper = onApplyWallpaper,
''',
'''            initialTab = selectedTab,
            onApplyWallpaper = onApplyWallpaper,
''',
"gallery invocation has no API-key action")

# 4) Avoid the marker race: the Launcher consumes and deletes the one-shot marker.
#    Asset and license still get SHA-256 verified. Marker completion is instead
#    confirmed through a separate persistent acknowledgement file.
p = APP / "AppRoot.kt"
s = p.read_text()
once(p,
'''private suspend fun writePbsWallpaperViaThemeProvider(
    graph: AppGraph,
    session: TvSession,
    fileName: String,
    bytes: ByteArray,
) {''',
'''private suspend fun writePbsWallpaperViaThemeProvider(
    graph: AppGraph,
    session: TvSession,
    fileName: String,
    bytes: ByteArray,
    verifyAfterWrite: Boolean = true,
) {''',
"ThemeProvider writer supports consumed marker")

verify_block = '''        val verify = session.exec(ShellLine("content read --uri " + uri + " | sha256sum"),
            ExecSpec(timeoutMs = 30000, idleTimeoutMs = 10000, stdoutCap = 4096, stderrCap = 4096,
                retry = RetryClass.IDEMPOTENT_READ))
        val actual = Regex("(?i)\\\\b([0-9a-f]{64})\\\\b").find(verify.stdout)?.groupValues?.get(1)?.lowercase()
        if (verify.exit != 0 || actual != expected) {
            throw IllegalStateException("Verifikasi SHA-256 ThemeProvider gagal untuk " + fileName +
                "; expected=" + expected + "; actual=" + (actual ?: "tidak terbaca"))
        }
'''
verify_wrapped = '''        if (verifyAfterWrite) {
            val verify = session.exec(ShellLine("content read --uri " + uri + " | sha256sum"),
                ExecSpec(timeoutMs = 30000, idleTimeoutMs = 10000, stdoutCap = 4096, stderrCap = 4096,
                    retry = RetryClass.IDEMPOTENT_READ))
            val actual = Regex("(?i)\\\\b([0-9a-f]{64})\\\\b").find(verify.stdout)?.groupValues?.get(1)?.lowercase()
            if (verify.exit != 0 || actual != expected) {
                throw IllegalStateException("Verifikasi SHA-256 ThemeProvider gagal untuk " + fileName +
                    "; expected=" + expected + "; actual=" + (actual ?: "tidak terbaca"))
            }
        }
'''
once(p, verify_block, verify_wrapped, "skip post-write hash read only for one-shot marker")

old_apply = '''        // The marker is last: Launcher cannot select a partially transferred asset.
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
'''
new_apply = '''        // Clear a previous acknowledgement. The new acknowledgement is written by
        // Launcher only after it commits the wallpaper selection and consumes this marker.
        val ackUri = "content://com.gathin.tvhome.theme/pbs-wallpapers/pbs-manager-ack.txt"
        runCatching {
            session.exec(ShellLine("content delete --uri " + ackUri),
                ExecSpec(timeoutMs = 15000, idleTimeoutMs = 5000, stdoutCap = 1024, stderrCap = 1024,
                    retry = RetryClass.IDEMPOTENT_WRITE))
        }

        // Marker is the final write. Do not read/hash it afterwards: Launcher may consume
        // and delete it immediately. The persistent ack below is the completion signal.
        val markerName = "pbs-manager-current.txt"
        writePbsWallpaperViaThemeProvider(
            graph, session, markerName, fileName.toByteArray(Charsets.UTF_8), verifyAfterWrite = false
        )

        for (attempt in 0 until 30) {
            delay(1000)
            val check = runCatching {
                session.exec(ShellLine("content read --uri " + ackUri),
                    ExecSpec(timeoutMs = 10000, idleTimeoutMs = 5000, stdoutCap = 1024, stderrCap = 1024,
                        retry = RetryClass.IDEMPOTENT_READ))
            }.getOrNull() ?: continue
            if (check.exit == 0 && check.stdout.trim() == fileName) {
                runCatching {
                    session.exec(ShellLine("content delete --uri " + ackUri),
                        ExecSpec(timeoutMs = 10000, idleTimeoutMs = 5000, stdoutCap = 1024, stderrCap = 1024,
                            retry = RetryClass.IDEMPOTENT_WRITE))
                }
                return true
            }
        }
        return false
'''
once(p, old_apply, new_apply, "Manager waits for durable Launcher acknowledgement")

# 5) Release gates: fail the build if either gallery regains cross-tabs/API controls,
#    or if the video transfer and acknowledgement path is missing.
gallery = (FEATURE / "WallpaperStudio.kt").read_text()
look = (FEATURE / "LookSheet.kt").read_text()
root = (APP / "AppRoot.kt").read_text()
more = (ROOT / "ui/design/src/main/kotlin/tv/cleanyour/ui/design/component/LookMorePage.kt").read_text()
checks = {
    "image and live wallpaper remain separate More options routes":
        "onWallpaper = { wallpaperStudioTab = 0 }" in look and "onLiveWallpaper = { wallpaperStudioTab = 1 }" in look,
    "image/live gallery has no tabs":
        "FilterChip(" not in gallery and "var tab by remember" not in gallery,
    "gallery has no API-key controls":
        "onManageApiKey" not in gallery and "Kelola API Key" not in gallery and "Pixabay API key tersimpan di Manager" not in gallery,
    "Pixabay API Key remains a separate More options row":
        "cyt_look_pixabay_key_item" in more,
    "gallery uses the Manager's saved API key":
        "pixabayApiKey.trim()" in gallery and "pixabayApiKey.isBlank()" in gallery,
    "live video rendition is bounded":
        "maxVideoBytes" in gallery and "val selected = when" in gallery,
    "download validates MP4 container":
        'brand != "ftyp"' in gallery,
    "gallery has Put it on the TV action":
        "Put it on the TV" in gallery,
    "Manager does not verify the consumed marker after writing":
        "verifyAfterWrite = false" in root and "pbs-manager-ack.txt" in root,
    "Manager waits for Launcher acknowledgement":
        'check.stdout.trim() == fileName' in root and "0 until 30" in root,
    "Launcher acknowledgement is used for image and video":
        "applyPbsWallpaper(graph, TvId(key.tvId), fileName, bytes, attribution)" in root,
}
for name, ok in checks.items():
    print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()):
    raise SystemExit(1)

print("PBS CleanYourTV v1.0.11 Manager wallpaper separation and live-video handoff patch applied.")
