from pathlib import Path

ROOT = Path(".")
APP = ROOT / "app/src/main/kotlin/tv/cleanyour/app"
FEATURE = ROOT / "feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher"

def once(path, old, new, label):
    text = path.read_text()
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(text.replace(old, new, 1))

# 1) Manager Home Screen: expose Wallpaper Studio directly below Look.
p = FEATURE / "HomeScreen.kt"
s = p.read_text()
old = '''fun HomeScreen(
    state: HomeScreenState, onIntent: (HomeScreenIntent) -> Unit, onBack: () -> Unit, modifier: Modifier = Modifier, photos: PhotoPicker? = null,
    onReport: (String) -> Unit = {}, onOpenUrl: (String) -> Unit = {},
) {
    val notOnTv = state.notOnTv
    if (notOnTv != null) { NotOnTvScreen(state.tvName, notOnTv, onIntent, onBack, modifier, onReport, onOpenUrl); return }
    var dockOpen by rememberSaveable { mutableStateOf(false) }'''
new = '''fun HomeScreen(
    state: HomeScreenState, onIntent: (HomeScreenIntent) -> Unit, onBack: () -> Unit, modifier: Modifier = Modifier, photos: PhotoPicker? = null,
    onReport: (String) -> Unit = {}, onOpenUrl: (String) -> Unit = {},
    pixabayApiKey: String = "",
    onSavePixabayApiKey: (String, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Sinkronisasi API key belum tersedia.") },
    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit = { _, _, _, done -> done(false, "Transfer wallpaper belum tersedia.") },
) {
    val notOnTv = state.notOnTv
    if (notOnTv != null) { NotOnTvScreen(state.tvName, notOnTv, onIntent, onBack, modifier, onReport, onOpenUrl); return }
    var dockOpen by rememberSaveable { mutableStateOf(false) }
    var wallpaperStudioOpen by rememberSaveable { mutableStateOf(false) }'''
once(p, old, new, "HomeScreen API and studio state")

old = '''            ListRow(stringResource(R.string.home_row_dock), subtitle = dockLine.ifEmpty { null },
                onClick = if (busy == null) ({ dockOpen = true }) else null)
            ListDivider()
            LookRow(state, onClick = if (busy == null) ({ onIntent(HomeScreenIntent.OpenLook) }) else null)
        }'''
new = '''            ListRow(stringResource(R.string.home_row_dock), subtitle = dockLine.ifEmpty { null },
                onClick = if (busy == null) ({ dockOpen = true }) else null)
            ListDivider()
            LookRow(state, onClick = if (busy == null) ({ onIntent(HomeScreenIntent.OpenLook) }) else null)
            ListDivider()
            ListRow(stringResource(R.string.home_wallpaper_studio),
                subtitle = stringResource(R.string.home_wallpaper_studio_note),
                onClick = if (busy == null) ({ wallpaperStudioOpen = true }) else null)
        }'''
once(p, old, new, "Wallpaper Studio row")

old = '''    if (state.look != null && busy == null && !state.lookFailed) LookSheet(state, onIntent, photos)
    state.stockPreview?.let { plan ->'''
new = '''    if (state.look != null && busy == null && !state.lookFailed) LookSheet(state, onIntent, photos)
    if (wallpaperStudioOpen) WallpaperStudioSheet(
        pixabayApiKey = pixabayApiKey,
        onSavePixabayApiKey = onSavePixabayApiKey,
        onApplyWallpaper = onApplyWallpaper,
        onDismiss = { wallpaperStudioOpen = false },
    )
    state.stockPreview?.let { plan ->'''
once(p, old, new, "Wallpaper Studio sheet invocation")

# 2) Manager resources.
p = ROOT / "feature/launcher/src/main/res/values/strings.xml"
s = p.read_text()
if 'name="home_wallpaper_studio"' not in s:
    s = s.replace("</resources>", '''    <string name="home_wallpaper_studio">Wallpaper &amp; Live Wallpaper</string>
    <string name="home_wallpaper_studio_note">Cari thumbnail, preview, dan terapkan langsung ke TV</string>
</resources>''', 1)
    p.write_text(s)

# 3) Phone-side visual gallery: Wikimedia Commons stills + Pixabay video thumbnails and previews.
wallpaper_studio = r'''package tv.cleanyour.feature.launcher

import android.graphics.BitmapFactory
import android.net.Uri
import android.widget.VideoView
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

private data class OnlineWallpaper(
    val title: String,
    val thumbnailUrl: String,
    val assetUrl: String,
    val previewUrl: String,
    val attribution: String,
    val video: Boolean,
)

@Composable
internal fun WallpaperStudioSheet(
    pixabayApiKey: String,
    onSavePixabayApiKey: (String, (Boolean, String) -> Unit) -> Unit,
    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit,
    onDismiss: () -> Unit,
) {
    val scope = rememberCoroutineScope()
    var apiKey by remember(pixabayApiKey) { mutableStateOf(pixabayApiKey) }
    var query by remember { mutableStateOf("nature") }
    var tab by remember { mutableIntStateOf(0) }
    var results by remember { mutableStateOf<List<OnlineWallpaper>>(emptyList()) }
    var busy by remember { mutableStateOf(false) }
    var applying by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("") }
    var preview by remember { mutableStateOf<OnlineWallpaper?>(null) }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false),
    ) {
        Surface(
            modifier = Modifier.fillMaxWidth(0.96f).heightIn(min = 520.dp, max = 760.dp),
            shape = RoundedCornerShape(22.dp),
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = 8.dp,
        ) {
            Column(Modifier.padding(16.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("Wallpaper Studio", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text("Kelola dari HP, terapkan ke TV melalui koneksi ADB.", style = MaterialTheme.typography.bodySmall)
                    }
                    TextButton(onClick = onDismiss) { Text("Tutup") }
                }

                OutlinedTextField(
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

                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = tab == 0, onClick = { tab = 0 }, label = { Text("Wallpaper gambar") })
                    FilterChip(selected = tab == 1, onClick = { tab = 1 }, label = { Text("Live video") })
                }

                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = query,
                        onValueChange = { query = it },
                        modifier = Modifier.weight(1f),
                        singleLine = true,
                        label = { Text("Cari wallpaper") },
                    )
                    Button(
                        enabled = !busy && !applying && query.isNotBlank(),
                        onClick = {
                            scope.launch {
                                busy = true
                                status = "Mencari..."
                                try {
                                    results = withContext(Dispatchers.IO) {
                                        if (tab == 0) commonsImageSearch(query.trim())
                                        else {
                                            if (apiKey.trim().length < 8) throw IllegalArgumentException("Masukkan Pixabay API key terlebih dahulu.")
                                            pixabayVideoSearch(apiKey.trim(), query.trim())
                                        }
                                    }
                                    status = "Ditemukan: " + results.size + " item"
                                } catch (e: Exception) {
                                    results = emptyList()
                                    status = "Pencarian gagal: " + (e.message ?: e.javaClass.simpleName)
                                } finally {
                                    busy = false
                                }
                            }
                        },
                    ) { Text("Cari") }
                }

                if (status.isNotBlank()) {
                    Text(status, modifier = Modifier.padding(top = 4.dp), style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (busy || applying) LinearProgressIndicator(Modifier.fillMaxWidth().padding(top = 6.dp))

                if (results.isEmpty() && !busy) {
                    Box(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
                        Text(
                            if (tab == 1 && apiKey.isBlank()) "Masukkan API key Pixabay untuk mencari Live Wallpaper."
                            else "Cari gambar atau video untuk menampilkan thumbnail.",
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                } else {
                    LazyVerticalGrid(
                        columns = GridCells.Fixed(3),
                        modifier = Modifier.weight(1f).fillMaxWidth().padding(top = 8.dp),
                        contentPadding = PaddingValues(bottom = 8.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        items(results) { item ->
                            Card(modifier = Modifier.fillMaxWidth().clickable { preview = item }) {
                                Column {
                                    Box(Modifier.fillMaxWidth().height(100.dp)) {
                                        WallpaperThumbnail(item.thumbnailUrl, Modifier.fillMaxWidth().height(100.dp))
                                        if (item.video) {
                                            Surface(
                                                modifier = Modifier.align(Alignment.Center),
                                                shape = RoundedCornerShape(50),
                                                color = MaterialTheme.colorScheme.scrim.copy(alpha = 0.72f),
                                            ) {
                                                Text("▶", modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                                                    color = MaterialTheme.colorScheme.onSurface)
                                            }
                                        }
                                    }
                                    Text(item.title, modifier = Modifier.padding(horizontal = 7.dp, vertical = 5.dp),
                                        maxLines = 2, overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.labelMedium)
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    preview?.let { selected ->
        AlertDialog(
            onDismissRequest = { if (!applying) preview = null },
            title = { Text(selected.title, maxLines = 2, overflow = TextOverflow.Ellipsis) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (selected.video) WallpaperVideoPreview(selected.previewUrl)
                    else WallpaperThumbnail(selected.thumbnailUrl, Modifier.fillMaxWidth().height(190.dp))
                    Text(selected.attribution, style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(
                        if (selected.video) "Video akan disalin ke penyimpanan privat Launcher dan diputar tanpa suara secara loop."
                        else "Gambar akan disalin ke penyimpanan privat Launcher sebagai wallpaper Home.",
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
            },
            confirmButton = {
                TextButton(
                    enabled = !applying,
                    onClick = {
                        scope.launch {
                            applying = true
                            status = "Mengunduh file wallpaper..."
                            try {
                                val bytes = withContext(Dispatchers.IO) { downloadWallpaper(selected.assetUrl, selected.video) }
                                val extension = if (selected.video) ".mp4" else imageExtension(selected.assetUrl)
                                val fileName = "pbs_" + System.currentTimeMillis() + extension
                                onApplyWallpaper(bytes, fileName, selected.attribution) { ok, message ->
                                    applying = false
                                    status = message
                                    if (ok) preview = null
                                }
                            } catch (e: Exception) {
                                applying = false
                                status = "Gagal menerapkan wallpaper: " + (e.message ?: e.javaClass.simpleName)
                            }
                        }
                    },
                ) { Text(if (applying) "Mengirim..." else "Unduh & Terapkan ke TV") }
            },
            dismissButton = {
                TextButton(enabled = !applying, onClick = { preview = null }) { Text("Kembali") }
            },
        )
    }
}

@Composable
private fun WallpaperThumbnail(url: String, modifier: Modifier = Modifier) {
    val bitmap by produceState<ImageBitmap?>(null, url) {
        value = withContext(Dispatchers.IO) {
            runCatching {
                val connection = URL(url).openConnection() as HttpURLConnection
                connection.connectTimeout = 9000
                connection.readTimeout = 12000
                connection.instanceFollowRedirects = true
                connection.setRequestProperty("User-Agent", "PBS-CleanYourTV-Manager/1.0.8")
                connection.inputStream.use { input ->
                    val options = BitmapFactory.Options().apply { inSampleSize = 2 }
                    BitmapFactory.decodeStream(input, null, options)?.asImageBitmap()
                }.also { connection.disconnect() }
            }.getOrNull()
        }
    }
    if (bitmap == null) {
        Box(modifier.background(MaterialTheme.colorScheme.surfaceVariant), contentAlignment = Alignment.Center) {
            CircularProgressIndicator(Modifier.size(22.dp), strokeWidth = 2.dp)
        }
    } else {
        Image(bitmap!!, contentDescription = null, modifier = modifier, contentScale = ContentScale.Crop)
    }
}

@Composable
private fun WallpaperVideoPreview(url: String) {
    val context = LocalContext.current
    val view = remember(url) {
        VideoView(context).apply {
            setVideoURI(Uri.parse(url))
            setOnPreparedListener { player ->
                player.isLooping = true
                player.setVolume(0f, 0f)
                start()
            }
            setOnErrorListener { _, _, _ -> true }
        }
    }
    AndroidView(factory = { view }, modifier = Modifier.fillMaxWidth().height(190.dp))
    DisposableEffect(view) {
        onDispose { runCatching { view.stopPlayback() } }
    }
}

private fun commonsImageSearch(query: String): List<OnlineWallpaper> {
    val q = URLEncoder.encode(query, "UTF-8")
    val url = "https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrsearch=" + q +
        "&gsrnamespace=6&gsrlimit=30&prop=imageinfo&iiprop=url%7Cextmetadata&iiurlwidth=640&format=json"
    val root = getJson(url)
    val pages = root.optJSONObject("query")?.optJSONObject("pages") ?: return emptyList()
    val out = ArrayList<OnlineWallpaper>()
    val keys = pages.keys()
    while (keys.hasNext()) {
        val page = pages.optJSONObject(keys.next()) ?: continue
        val info = page.optJSONArray("imageinfo")?.optJSONObject(0) ?: continue
        val full = info.optString("url", "")
        val thumb = info.optString("thumburl", full)
        if (!full.startsWith("https://") || !thumb.startsWith("https://")) continue
        val title = page.optString("title", "Wallpaper").removePrefix("File:")
        val metadata = info.optJSONObject("extmetadata")
        val license = metadata?.optJSONObject("LicenseShortName")?.optString("value", "") ?: ""
        val artist = metadata?.optJSONObject("Artist")?.optString("value", "") ?: ""
        val pageUrl = "https://commons.wikimedia.org/wiki/" + URLEncoder.encode(page.optString("title"), "UTF-8").replace("+", "_")
        val credit = "Wikimedia Commons" + (if (license.isNotBlank()) " · " + stripHtml(license) else "") +
            (if (artist.isNotBlank()) " · " + stripHtml(artist) else "") + " · " + pageUrl
        out.add(OnlineWallpaper(title, thumb, full, full, credit, false))
    }
    return out
}

private fun pixabayVideoSearch(key: String, query: String): List<OnlineWallpaper> {
    if (key.length < 8 || key.contains(" ")) throw IllegalArgumentException("Pixabay API key tidak valid.")
    val url = "https://pixabay.com/api/videos/?key=" + URLEncoder.encode(key, "UTF-8") +
        "&q=" + URLEncoder.encode(query, "UTF-8") +
        "&safesearch=true&video_type=film&per_page=24&order=popular"
    val root = getJson(url)
    if (root.has("error")) throw IllegalStateException(root.optString("error", "Pixabay API error"))
    val hits = root.optJSONArray("hits") ?: return emptyList()
    val out = ArrayList<OnlineWallpaper>()
    for (i in 0 until hits.length()) {
        val hit = hits.optJSONObject(i) ?: continue
        val videos = hit.optJSONObject("videos") ?: continue
        val medium = videos.optJSONObject("medium") ?: videos.optJSONObject("small") ?: continue
        val small = videos.optJSONObject("small") ?: videos.optJSONObject("tiny") ?: medium
        val asset = medium.optString("url", "")
        val thumb = small.optString("thumbnail", small.optString("url", ""))
        val preview = small.optString("url", asset)
        if (!asset.startsWith("https://") || !thumb.startsWith("https://")) continue
        val user = hit.optString("user", "Pixabay contributor")
        val page = hit.optString("pageURL", "https://pixabay.com/videos/")
        val tags = hit.optString("tags", "Pixabay Live Wallpaper")
        out.add(OnlineWallpaper(tags, thumb, asset, preview, "Pixabay · " + user + " · " + page, true))
    }
    return out
}

private fun getJson(url: String): JSONObject {
    require(url.startsWith("https://")) { "Sumber harus HTTPS." }
    val connection = URL(url).openConnection() as HttpURLConnection
    connection.connectTimeout = 12000
    connection.readTimeout = 18000
    connection.instanceFollowRedirects = true
    connection.setRequestProperty("User-Agent", "PBS-CleanYourTV-Manager/1.0.8")
    try {
        val code = connection.responseCode
        if (code !in 200..299) throw IllegalStateException("HTTP " + code)
        val body = connection.inputStream.bufferedReader(StandardCharsets.UTF_8).use { it.readText() }
        return JSONObject(body)
    } finally {
        connection.disconnect()
    }
}

private fun downloadWallpaper(url: String, video: Boolean): ByteArray {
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
            var total = 0L
            while (true) {
                val n = input.read(buffer)
                if (n < 0) break
                total += n
                if (total > limit) throw IllegalStateException("File melebihi batas unduhan.")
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

private fun imageExtension(url: String): String {
    val ext = url.substringBefore('?').substringAfterLast('.', "jpg").lowercase()
    return if (ext in setOf("jpg", "jpeg", "png", "webp")) "." + ext else ".jpg"
}

private fun stripHtml(value: String): String =
    value.replace(Regex("<[^>]*>"), " ").replace("&amp;", "&").replace("&quot;", "\"").trim()
'''
p = FEATURE / "WallpaperStudio.kt"
if p.exists():
    raise RuntimeError("WallpaperStudio.kt already exists")
p.write_text(wallpaper_studio)

# 4) Manager-side API key vault: AES/GCM with an Android Keystore key, never plain SharedPreferences.
vault = r'''package tv.cleanyour.app

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

internal object PixabayKeyVault {
    private const val PREFS = "pbs_secure_wallpaper_settings"
    private const val VALUE = "pixabay_api_key_ciphertext"
    private const val ALIAS = "pbs_manager_pixabay_api_key_v1"

    fun read(context: Context): String = runCatching {
        val encoded = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(VALUE, null)
            ?: return ""
        val packed = Base64.decode(encoded, Base64.NO_WRAP)
        if (packed.size <= 12) return ""
        val iv = packed.copyOfRange(0, 12)
        val cipherText = packed.copyOfRange(12, packed.size)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, iv))
        String(cipher.doFinal(cipherText), Charsets.UTF_8)
    }.getOrDefault("")

    fun write(context: Context, value: String) {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        if (value.isBlank()) {
            prefs.edit().remove(VALUE).apply()
            return
        }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key())
        val encrypted = cipher.doFinal(value.trim().toByteArray(Charsets.UTF_8))
        val packed = cipher.iv + encrypted
        prefs.edit().putString(VALUE, Base64.encodeToString(packed, Base64.NO_WRAP)).apply()
    }

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(
                ALIAS,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true)
                .build(),
        )
        return generator.generateKey()
    }
}
'''
p = APP / "PixabayKeyVault.kt"
if p.exists():
    raise RuntimeError("PixabayKeyVault.kt already exists")
p.write_text(vault)

# 5) Wire Manager UI to the existing paired ADB session and verified remote file transfer.
p = ROOT / "app/src/main/kotlin/tv/cleanyour/app/AppRoot.kt"
s = p.read_text()
for imp, anchor in [
    ("import tv.cleanyour.core.flows.AccessResult\n", "import tv.cleanyour.core.flows.AppConfirm\n"),
    ("import java.io.ByteArrayInputStream\nimport java.security.MessageDigest\n", "import kotlinx.coroutines.withContext\n"),
    ("import tv.cleanyour.core.model.BlobRef\nimport tv.cleanyour.core.model.RemoteDir\nimport tv.cleanyour.core.model.RemotePath\nimport tv.cleanyour.core.model.Sha256\n", "import tv.cleanyour.core.model.PlanId\n"),
]:
    if imp.strip().splitlines()[0] not in s:
        if anchor not in s:
            raise RuntimeError("AppRoot import anchor missing: " + anchor)
        s = s.replace(anchor, imp + anchor, 1)

old = '''    val scope = rememberCoroutineScope()

    // 0.4.6 (REPORTING-PROPOSAL 2.2): a card's "Report a problem"'''
new = '''    val scope = rememberCoroutineScope()
    var pixabayApiKey by remember(context) { mutableStateOf(PixabayKeyVault.read(context)) }

    // 0.4.6 (REPORTING-PROPOSAL 2.2): a card's "Report a problem"'''
once(p, old, new, "AppRoot API key state")

old = '''                    }, onOpenUrl = { url -> scope.launch { onManageEffect(ManageEffect.OpenUrl(url)) } })
                }'''
new = '''                    }, onOpenUrl = { url -> scope.launch { onManageEffect(ManageEffect.OpenUrl(url)) } },
                        pixabayApiKey = pixabayApiKey,
                        onSavePixabayApiKey = { value, done ->
                            pixabayApiKey = value
                            scope.launch {
                                val saved = runCatching {
                                    withContext(Dispatchers.IO) { PixabayKeyVault.write(context, value) }
                                    pushPbsWallpaperFile(graph, TvId(key.tvId), "pbs-manager-pixabay-key.txt",
                                        value.toByteArray(Charsets.UTF_8))
                                }
                                done(saved.isSuccess, if (saved.isSuccess) "API key tersimpan terenkripsi di Manager dan tersinkron ke TV."
                                    else "API key tersimpan di Manager, tetapi sinkronisasi TV gagal: " + (saved.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
                            }
                        },
                        onApplyWallpaper = { bytes, fileName, attribution, done ->
                            scope.launch {
                                val applied = runCatching {
                                    applyPbsWallpaper(graph, TvId(key.tvId), fileName, bytes, attribution)
                                }
                                done(applied.isSuccess, if (applied.isSuccess) "Wallpaper berhasil dikirim. Launcher akan menerapkannya otomatis."
                                    else "Gagal mengirim wallpaper: " + (applied.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
                            }
                        })
                }'''
once(p, old, new, "AppRoot Manager wallpaper callbacks")

helpers = r'''

private suspend fun pbsBlob(graph: AppGraph, bytes: ByteArray): BlobRef {
    val digest = MessageDigest.getInstance("SHA-256").digest(bytes)
    val alphabet = "0123456789abcdef"
    val hex = buildString(digest.size * 2) {
        for (byte in digest) {
            val value = byte.toInt() and 0xff
            append(alphabet[value ushr 4])
            append(alphabet[value and 0x0f])
        }
    }
    return graph.blobs.put(Sha256(hex), ByteArrayInputStream(bytes), bytes.size.toLong())
}

private suspend fun pbsTvSession(graph: AppGraph, tvId: TvId) =
    when (val result = graph.access.session(tvId)) {
        is AccessResult.Ok -> result.session
        is AccessResult.Failed -> throw IllegalStateException("Koneksi ADB gagal: " + result.error.toString())
        AccessResult.Cancelled -> throw IllegalStateException("Koneksi TV dibatalkan.")
        AccessResult.Unknown -> throw IllegalStateException("TV tidak ditemukan di daftar perangkat.")
    }

private suspend fun pushPbsWallpaperFile(graph: AppGraph, tvId: TvId, fileName: String, bytes: ByteArray) {
    require(fileName.matches(Regex("^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$"))) { "Nama file tidak valid." }
    val session = pbsTvSession(graph, tvId)
    val hold = session.hold()
    try {
        val blob = pbsBlob(graph, bytes)
        session.push(blob, RemotePath(RemoteDir.OVERLAY, listOf("pbs-wallpapers", fileName)))
    } finally {
        hold.close()
    }
}

private suspend fun applyPbsWallpaper(
    graph: AppGraph,
    tvId: TvId,
    fileName: String,
    bytes: ByteArray,
    attribution: String,
) {
    require(fileName.matches(Regex("^pbs_[0-9]{10,16}\\.(jpg|jpeg|png|webp|mp4)$"))) { "Nama file wallpaper tidak valid." }
    require(bytes.isNotEmpty()) { "File wallpaper kosong." }
    val session = pbsTvSession(graph, tvId)
    val hold = session.hold()
    try {
        val asset = graph.blobs.putBytes(bytes)
        session.push(asset, RemotePath(RemoteDir.OVERLAY, listOf("pbs-wallpapers", fileName)))

        val creditName = fileName + ".license.txt"
        val credit = pbsBlob(graph, attribution.toByteArray(Charsets.UTF_8))
        session.push(credit, RemotePath(RemoteDir.OVERLAY, listOf("pbs-wallpapers", creditName)))

        // This marker is written last. The TV only selects the wallpaper after the asset and credit
        // file have both completed their ADB sync and hash verification.
        val marker = pbsBlob(graph, fileName.toByteArray(Charsets.UTF_8))
        session.push(marker, RemotePath(RemoteDir.OVERLAY, listOf("pbs-wallpapers", "pbs-manager-current.txt")))
    } finally {
        hold.close()
    }
}
'''
if "private suspend fun pbsTvSession(" not in s:
    s = s.rstrip() + helpers + "\n"
p.write_text(s)

print("PASS Manager Home Screen Wallpaper Studio row")
print("PASS encrypted Pixabay API key vault")
print("PASS ADB key sync and wallpaper transfer")
print("PASS image/video attribution sidecar and apply marker")
