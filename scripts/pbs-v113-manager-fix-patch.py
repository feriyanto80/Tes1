from pathlib import Path
import re

ROOT = Path(".")
APP = ROOT / "app/src/main/kotlin/tv/cleanyour/app"
APP_MANIFEST = ROOT / "app/src/main/AndroidManifest.xml"
APP_GRADLE = ROOT / "app/build.gradle.kts"
FEATURE = ROOT / "feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher"
FEATURE_GRADLE = ROOT / "feature/launcher/build.gradle.kts"

def once(path, old, new, label):
    s = path.read_text()
    n = s.count(old)
    if n != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {n}")
    path.write_text(s.replace(old, new, 1))

def add_import(path, line):
    s = path.read_text()
    if line not in s:
        anchor = "package " + s.splitlines()[0].split("package ", 1)[1] + "\n"
        if anchor not in s:
            raise RuntimeError("Package/import insertion anchor missing in " + str(path))
        path.write_text(s.replace(anchor, anchor + "\n" + line, 1))

# ---------------------------------------------------------------------------
# 1) Phone Manager runtime permission: request Location only after install/update.
# Android itself must show and receive the user's approval; Android apps cannot
# silently grant runtime permissions.
# ---------------------------------------------------------------------------
manifest = APP_MANIFEST.read_text()
if 'android.permission.ACCESS_FINE_LOCATION' not in manifest:
    anchor = '    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />'
    block = anchor + '''
    <!-- PBS prayer schedule: phone GPS / network location, foreground use only. -->
    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />'''
    if manifest.count(anchor) != 1:
        raise RuntimeError("Manager manifest location permission anchor mismatch")
    manifest = manifest.replace(anchor, block, 1)
    APP_MANIFEST.write_text(manifest)

# ---------------------------------------------------------------------------
# 2) Gemini AQ.* key: every independent Manager validation must agree.
# Actual API authentication is still tested against Google's models endpoint.
# ---------------------------------------------------------------------------
vault = APP / "GeminiKeyVault.kt"
s = vault.read_text()
old = 'value.matches(Regex("[A-Za-z0-9_-]{20,256}"))'
new = 'value.matches(Regex("[A-Za-z0-9._-]{20,512}"))'
if old in s:
    s = s.replace(old, new, 1)
elif new not in s:
    raise RuntimeError("GeminiKeyVault legacy validator not found")
vault.write_text(s)

# ---------------------------------------------------------------------------
# 3) Phone GPS provider. Uses fresh last-known position as a fallback and
# requests a current fix from GPS/network providers with a bounded timeout.
# ---------------------------------------------------------------------------
phone_location = r'''package tv.cleanyour.feature.launcher

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper

internal object PbsPhoneLocation {
    fun request(context: Context, callback: (Location?, String?) -> Unit) {
        val fine = context.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
        val coarse = context.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
        if (!fine && !coarse) {
            callback(null, "Izin lokasi HP belum diberikan. Izinkan akses lokasi untuk mengambil GPS.")
            return
        }

        val manager = context.getSystemService(LocationManager::class.java)
        if (manager == null) {
            callback(null, "Layanan lokasi Android tidak tersedia.")
            return
        }

        val providers = listOf(LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER)
            .filter { provider -> runCatching { manager.isProviderEnabled(provider) }.getOrDefault(false) }
        if (providers.isEmpty()) {
            callback(null, "Aktifkan Lokasi/GPS HP, lalu coba kembali.")
            return
        }

        val handler = Handler(Looper.getMainLooper())
        var best: Location? = null
        var finished = false
        var listener: LocationListener? = null
        var timeout: Runnable? = null

        fun finish(location: Location?, error: String?) {
            if (finished) return
            finished = true
            timeout?.let { handler.removeCallbacks(it) }
            listener?.let { runCatching { manager.removeUpdates(it) } }
            callback(location, error)
        }

        // A recent cached fix keeps the UI useful when a fresh GPS fix takes longer.
        for (provider in providers) {
            val cached = runCatching { manager.getLastKnownLocation(provider) }.getOrNull() ?: continue
            val age = System.currentTimeMillis() - cached.time
            if (age in 0..7_200_000L && (best == null || cached.accuracy < best!!.accuracy)) best = cached
        }

        timeout = Runnable {
            if (best != null) finish(best, null)
            else finish(null, "Lokasi belum ditemukan. Pastikan GPS dan koneksi lokasi HP aktif.")
        }
        handler.postDelayed(timeout!!, 20_000L)

        if (Build.VERSION.SDK_INT >= 30) {
            for (provider in providers) {
                try {
                    manager.getCurrentLocation(provider, CancellationSignal(), context.mainExecutor) { location ->
                        if (finished || location == null) return@getCurrentLocation
                        if (best == null || !best!!.hasAccuracy() ||
                            (location.hasAccuracy() && location.accuracy < best!!.accuracy)) best = location
                        if (!location.hasAccuracy() || location.accuracy <= 250f) finish(location, null)
                    }
                } catch (_: SecurityException) {
                    // Approximate-only permission can reject the GPS provider; network may still work.
                } catch (_: RuntimeException) {
                    // Keep the other provider and bounded timeout alive.
                }
            }
        } else {
            listener = object : LocationListener {
                override fun onLocationChanged(location: Location) {
                    if (finished) return
                    if (best == null || !best!!.hasAccuracy() ||
                        (location.hasAccuracy() && location.accuracy < best!!.accuracy)) best = location
                    if (!location.hasAccuracy() || location.accuracy <= 250f) finish(location, null)
                }
                override fun onProviderEnabled(provider: String) {}
                override fun onProviderDisabled(provider: String) {}
                @Deprecated("Deprecated in Java")
                override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}
            }
            var requested = false
            for (provider in providers) {
                try {
                    manager.requestLocationUpdates(provider, 1000L, 0f, listener!!, Looper.getMainLooper())
                    requested = true
                } catch (_: SecurityException) {
                    // The other provider may be available with approximate location.
                } catch (_: RuntimeException) {
                    // The other provider may still work.
                }
            }
            if (!requested && best == null) finish(null, "Tidak dapat meminta lokasi GPS dari Android.")
        }
    }
}
'''
p = FEATURE / "PbsPhoneLocation.kt"
if p.exists():
    raise RuntimeError("PbsPhoneLocation.kt already exists")
p.write_text(phone_location)

# ---------------------------------------------------------------------------
# 4) Wikimedia Commons catalogue. Only audio files with explicit reusable
# CC / CC0 / public-domain metadata are offered. Attribution is preserved.
# ---------------------------------------------------------------------------
online_catalog = r'''package tv.cleanyour.feature.launcher

import android.text.Html
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.util.Locale

internal data class PbsOnlineAdzanTrack(
    val title: String,
    val artist: String,
    val license: String,
    val licenseUrl: String,
    val mime: String,
    val sizeBytes: Long,
    val downloadUrl: String,
    val pageUrl: String,
) {
    fun attribution(): String = buildString {
        appendLine("PBS CleanYourTV online adzan source receipt")
        appendLine("Title: " + title)
        appendLine("Creator: " + artist)
        appendLine("License: " + license)
        if (licenseUrl.isNotBlank()) appendLine("License URL: " + licenseUrl)
        appendLine("Source page: " + pageUrl)
        appendLine("Original MIME: " + mime)
        appendLine("Downloaded from Wikimedia Commons; audio stored unchanged.")
    }
}

internal object PbsOnlineAdzanCatalog {
    private const val MAX_BYTES = 15L * 1024L * 1024L
    private const val MIN_BYTES = 32L * 1024L
    private const val API = "https://commons.wikimedia.org/w/api.php"

    fun search(term: String): List<PbsOnlineAdzanTrack> {
        val query = term.trim().ifBlank { "adhan" }.take(80)
        val encoded = URLEncoder.encode(query, "UTF-8")
        val endpoint = API +
            "?action=query&format=json&generator=search&gsrsearch=" + encoded +
            "&gsrnamespace=6&gsrlimit=30&prop=imageinfo" +
            "&iiprop=url%7Csize%7Cmime%7Cextmetadata" +
            "&iiextmetadatafilter=Artist%7CCredit%7CLicenseShortName%7CLicenseUrl%7CUsageTerms"
        val connection = URL(endpoint).openConnection() as HttpURLConnection
        connection.connectTimeout = 12000
        connection.readTimeout = 20000
        connection.setRequestProperty("User-Agent", "PBS-CleanYourTV/1.0.13 (Android; Wikimedia Commons audio catalogue)")
        try {
            val code = connection.responseCode
            if (code !in 200..299) throw IllegalStateException("Wikimedia Commons HTTP " + code)
            val body = connection.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            val pages = JSONObject(body).optJSONObject("query")?.optJSONObject("pages") ?: return emptyList()
            val result = ArrayList<PbsOnlineAdzanTrack>()
            val keys = pages.keys()
            while (keys.hasNext() && result.size < 25) {
                val page = pages.optJSONObject(keys.next()) ?: continue
                val info = page.optJSONArray("imageinfo")?.optJSONObject(0) ?: continue
                val mime = info.optString("mime").lowercase(Locale.ROOT)
                if (mime !in setOf("audio/mpeg", "audio/ogg", "audio/opus", "audio/wav",
                        "audio/x-wav", "audio/flac", "audio/mp4", "audio/aac")) continue
                val size = info.optLong("size", 0L)
                if (size !in MIN_BYTES..MAX_BYTES) continue
                val meta = info.optJSONObject("extmetadata") ?: continue
                val license = field(meta, "LicenseShortName")
                val licenseUpper = license.uppercase(Locale.ROOT)
                val reusable = licenseUpper.contains("CC0") ||
                    licenseUpper.contains("PUBLIC DOMAIN") ||
                    (licenseUpper.contains("CC BY") && !licenseUpper.contains("NC"))
                if (!reusable) continue
                val direct = info.optString("url")
                if (!direct.startsWith("https://")) continue
                val title = page.optString("title").removePrefix("File:")
                val artist = field(meta, "Artist").ifBlank { field(meta, "Credit") }.ifBlank { "Tidak disebutkan" }
                val licenseUrl = field(meta, "LicenseUrl")
                val pageUrl = "https://commons.wikimedia.org/wiki/" +
                    URLEncoder.encode(page.optString("title"), "UTF-8").replace("+", "_")
                result.add(PbsOnlineAdzanTrack(title, artist, license, licenseUrl, mime, size, direct, pageUrl))
            }
            return result.sortedBy { it.title.lowercase(Locale.ROOT) }
        } finally {
            connection.disconnect()
        }
    }

    fun download(track: PbsOnlineAdzanTrack): ByteArray {
        require(track.downloadUrl.startsWith("https://commons.wikimedia.org/") ||
            track.downloadUrl.startsWith("https://upload.wikimedia.org/")) {
            "Alamat audio bukan sumber Wikimedia Commons yang diizinkan."
        }
        val connection = URL(track.downloadUrl).openConnection() as HttpURLConnection
        connection.connectTimeout = 15000
        connection.readTimeout = 30000
        connection.setRequestProperty("User-Agent", "PBS-CleanYourTV/1.0.13 (Android; Wikimedia Commons audio catalogue)")
        try {
            val code = connection.responseCode
            if (code !in 200..299) throw IllegalStateException("Unduhan audio HTTP " + code)
            val contentType = connection.contentType.orEmpty().substringBefore(";").lowercase(Locale.ROOT)
            if (!contentType.startsWith("audio/")) throw IllegalStateException("Respons unduhan bukan file audio.")
            val declared = connection.contentLengthLong
            if (declared > MAX_BYTES) throw IllegalArgumentException("Audio melebihi batas 15 MB.")
            val output = ByteArrayOutputStream()
            connection.inputStream.use { input ->
                val buffer = ByteArray(16384)
                var total = 0
                while (true) {
                    val n = input.read(buffer)
                    if (n < 0) break
                    total += n
                    if (total > MAX_BYTES) throw IllegalArgumentException("Audio melebihi batas 15 MB.")
                    output.write(buffer, 0, n)
                }
            }
            val bytes = output.toByteArray()
            if (bytes.size < MIN_BYTES) throw IllegalArgumentException("File audio terlalu kecil atau kosong.")
            return bytes
        } finally {
            connection.disconnect()
        }
    }

    private fun field(metadata: JSONObject, key: String): String {
        val raw = metadata.optJSONObject(key)?.optString("value").orEmpty()
        if (raw.isBlank()) return ""
        return Html.fromHtml(raw).toString().replace(Regex("\\s+"), " ").trim()
    }
}
'''
p = FEATURE / "PbsOnlineAdzanCatalog.kt"
if p.exists():
    raise RuntimeError("PbsOnlineAdzanCatalog.kt already exists")
p.write_text(online_catalog)

# ---------------------------------------------------------------------------
# 5) Manager UI: GPS autofill + online audio browser + AQ key validation.
# ---------------------------------------------------------------------------
sheet = FEATURE / "PbsTvSettingsSheet.kt"
s = sheet.read_text()
imports = [
    "import android.Manifest",
    "import android.content.Context",
    "import android.content.pm.PackageManager",
    "import android.location.Geocoder",
    "import android.media.MediaPlayer",
    "import androidx.activity.compose.rememberLauncherForActivityResult",
    "import androidx.activity.result.contract.ActivityResultContracts",
    "import androidx.compose.ui.platform.LocalContext",
    "import java.util.Locale",
]
for item in imports:
    if item not in s:
        anchor = "package tv.cleanyour.feature.launcher\n"
        if anchor not in s:
            raise RuntimeError("PbsTvSettingsSheet package anchor missing")
        s = s.replace(anchor, anchor + "\n" + item, 1)

s = s.replace('key.matches(Regex("[A-Za-z0-9_-]{20,256}"))',
              'key.matches(Regex("[A-Za-z0-9._-]{20,512}"))')
s = s.replace('placeholder = { Text("AIza…") }',
              'placeholder = { Text("AQ.… atau AIza…") }')
s = s.replace('PBS-CleanYourTV-Manager/1.0.12', 'PBS-CleanYourTV-Manager/1.0.13')

old_error = '''            val body = (c.errorStream ?: c.inputStream).bufferedReader(Charsets.UTF_8).use { it.readText() }
            throw IllegalStateException(when (code) {
                400, 401, 403 -> "API key Gemini ditolak."
                429 -> "Kuota Gemini sedang habis (HTTP 429)."
                else -> "Gemini HTTP " + code + ": " + body.take(180)
            })'''
new_error = '''            val errorBody = (c.errorStream ?: runCatching { c.inputStream }.getOrNull())
                ?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }.orEmpty()
            val detail = runCatching {
                JSONObject(errorBody).optJSONObject("error")?.optString("message").orEmpty()
            }.getOrDefault("").ifBlank { errorBody.take(180) }
            throw IllegalStateException(when (code) {
                400 -> "Permintaan Gemini ditolak (HTTP 400): " + detail
                401, 403 -> "API key Gemini tidak valid atau tidak memiliki akses: " + detail
                404 -> "Endpoint/model Gemini tidak ditemukan: " + detail
                429 -> "Kuota Gemini sedang habis (HTTP 429): " + detail
                else -> "Gemini HTTP " + code + ": " + detail
            })'''
if old_error in s:
    s = s.replace(old_error, new_error, 1)
elif "val errorBody = (c.errorStream" not in s:
    raise RuntimeError("Gemini error body handling anchor mismatch")

old_sig = '''    onManageGeminiKey: () -> Unit,
    onPickAdzan: (Boolean, (Boolean, String) -> Unit) -> Unit,
    onDismiss: () -> Unit,'''
new_sig = '''    onManageGeminiKey: () -> Unit,
    onPickAdzan: (Boolean, (Boolean, String) -> Unit) -> Unit,
    onUseOnlineAdzan: (Boolean, ByteArray, String, (Boolean, String) -> Unit) -> Unit,
    onDismiss: () -> Unit,'''
if old_sig not in s:
    if "onUseOnlineAdzan: (Boolean, ByteArray, String" not in s:
        raise RuntimeError("PbsTvSettingsSheet callback signature anchor mismatch")
else:
    s = s.replace(old_sig, new_sig, 1)

old_state = '''    var status by remember { mutableStateOf("") }
    var audioStatus by remember { mutableStateOf("") }
    val scope = rememberCoroutineScope()'''
new_state = '''    var status by remember { mutableStateOf("") }
    var audioStatus by remember { mutableStateOf("") }
    var locationStatus by remember { mutableStateOf("") }
    var locationBusy by remember { mutableStateOf(false) }
    var onlineAdzanOpen by remember { mutableStateOf(false) }
    var onlineAdzanSubuh by remember { mutableStateOf(false) }
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val fetchPhoneLocation: () -> Unit = {
        locationBusy = true
        locationStatus = "Mengambil lokasi GPS HP..."
        PbsPhoneLocation.request(context) { location, error ->
            if (location == null) {
                locationBusy = false
                locationStatus = error ?: "Lokasi HP tidak ditemukan."
            } else {
                scope.launch {
                    val place = withContext(Dispatchers.IO) {
                        runCatching {
                            if (!Geocoder.isPresent()) return@runCatching ""
                            val address = Geocoder(context, Locale("id", "ID"))
                                .getFromLocation(location.latitude, location.longitude, 1)
                                ?.firstOrNull()
                            listOfNotNull(address?.subLocality, address?.locality,
                                address?.subAdminArea, address?.adminArea)
                                .filter { it.isNotBlank() }.distinct().joinToString(", ")
                        }.getOrDefault("")
                    }
                    val label = place.ifBlank { "Lokasi GPS HP" }
                    draft = draft.copy(
                        prayerName = label,
                        prayerLat = String.format(Locale.US, "%.6f", location.latitude),
                        prayerLon = String.format(Locale.US, "%.6f", location.longitude),
                        prayerElev = if (location.hasAltitude()) String.format(Locale.US, "%.1f", location.altitude) else "0"
                    )
                    locationBusy = false
                    locationStatus = "Lokasi HP terisi: " + label
                }
            }
        }
    }
    val locationPermissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { grants ->
        if (grants[Manifest.permission.ACCESS_FINE_LOCATION] == true ||
            grants[Manifest.permission.ACCESS_COARSE_LOCATION] == true) {
            fetchPhoneLocation()
        } else {
            locationStatus = "Izin lokasi ditolak. Aktifkan izin Lokasi untuk Manager di pengaturan Android."
        }
    }
    val hasPhoneLocationPermission =
        context.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED ||
        context.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
    LaunchedEffect(Unit) {
        if (draft.prayerLat.isBlank() && draft.prayerLon.isBlank() && hasPhoneLocationPermission) {
            fetchPhoneLocation()
        }
    }'''
if old_state not in s:
    if "var locationStatus by remember" not in s:
        raise RuntimeError("PbsTvSettingsSheet state insertion anchor mismatch")
else:
    s = s.replace(old_state, new_state, 1)

old_coords = '''                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(draft.prayerLat, { draft = draft.copy(prayerLat = it) },
                            Modifier.weight(1f), singleLine = true, label = { Text("Latitude") })
                        OutlinedTextField(draft.prayerLon, { draft = draft.copy(prayerLon = it) },
                            Modifier.weight(1f), singleLine = true, label = { Text("Longitude") })
                    }
                    OutlinedTextField(draft.prayerElev'''
new_coords = '''                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(draft.prayerLat, { draft = draft.copy(prayerLat = it) },
                            Modifier.weight(1f), singleLine = true, label = { Text("Latitude") })
                        OutlinedTextField(draft.prayerLon, { draft = draft.copy(prayerLon = it) },
                            Modifier.weight(1f), singleLine = true, label = { Text("Longitude") })
                    }
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(enabled = !locationBusy, onClick = {
                            if (hasPhoneLocationPermission) fetchPhoneLocation()
                            else locationPermissionLauncher.launch(arrayOf(
                                Manifest.permission.ACCESS_COARSE_LOCATION,
                                Manifest.permission.ACCESS_FINE_LOCATION
                            ))
                        }) {
                            if (locationBusy) CircularProgressIndicator(Modifier.size(16.dp), strokeWidth = 2.dp)
                            else Text("Ambil GPS HP")
                        }
                        Text("Lokasi HP otomatis", style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if (locationStatus.isNotBlank()) Text(locationStatus, style = MaterialTheme.typography.bodySmall)
                    OutlinedTextField(draft.prayerElev'''
if old_coords not in s:
    if 'Text("Ambil GPS HP")' not in s:
        raise RuntimeError("Prayer coordinates GPS button anchor mismatch")
else:
    s = s.replace(old_coords, new_coords, 1)

old_audio = '''                    Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        TextButton(enabled = !busy, onClick = { onPickAdzan(false) { _, m -> audioStatus = m } }) { Text("Pilih suara adzan MP3") }
                        TextButton(enabled = !busy, onClick = { onPickAdzan(true) { _, m -> audioStatus = m } }) { Text("Pilih suara Subuh MP3") }
                    }
                    if (audioStatus.isNotBlank()) Text(audioStatus, style = MaterialTheme.typography.bodySmall)'''
new_audio = '''                    Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        TextButton(enabled = !busy, onClick = { onPickAdzan(false) { _, m -> audioStatus = m } }) { Text("Pilih suara adzan MP3") }
                        TextButton(enabled = !busy, onClick = { onPickAdzan(true) { _, m -> audioStatus = m } }) { Text("Pilih suara Subuh MP3") }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        TextButton(enabled = !busy, onClick = { onlineAdzanSubuh = false; onlineAdzanOpen = true }) {
                            Text("Katalog online adzan")
                        }
                        TextButton(enabled = !busy, onClick = { onlineAdzanSubuh = true; onlineAdzanOpen = true }) {
                            Text("Katalog online Subuh")
                        }
                    }
                    if (audioStatus.isNotBlank()) Text(audioStatus, style = MaterialTheme.typography.bodySmall)'''
if old_audio not in s:
    if "Katalog online adzan" not in s:
        raise RuntimeError("Online adzan buttons insertion anchor mismatch")
else:
    s = s.replace(old_audio, new_audio, 1)

old_end = '''    }
}

@Composable
internal fun GeminiApiKeyDialog('''
new_end = '''    }
    if (onlineAdzanOpen) OnlineAdzanLibraryDialog(
        subuh = onlineAdzanSubuh,
        onUse = onUseOnlineAdzan,
        onDismiss = { onlineAdzanOpen = false },
    )
}

@Composable
internal fun GeminiApiKeyDialog('''
if old_end not in s:
    if "if (onlineAdzanOpen) OnlineAdzanLibraryDialog" not in s:
        raise RuntimeError("Online adzan dialog render anchor mismatch")
else:
    s = s.replace(old_end, new_end, 1)

# Replace the API-key test implementation's generic legacy validator and append
# the Commons catalogue UI. The API key is sent only in x-goog-api-key.
online_ui = r'''

@Composable
private fun OnlineAdzanLibraryDialog(
    subuh: Boolean,
    onUse: (Boolean, ByteArray, String, (Boolean, String) -> Unit) -> Unit,
    onDismiss: () -> Unit,
) {
    val scope = rememberCoroutineScope()
    var query by remember { mutableStateOf("adhan") }
    var tracks by remember { mutableStateOf<List<PbsOnlineAdzanTrack>>(emptyList()) }
    var searching by remember { mutableStateOf(false) }
    var busyUrl by remember { mutableStateOf("") }
    var status by remember { mutableStateOf("Mencari rekaman adzan berlisensi terbuka di Wikimedia Commons...") }
    var player by remember { mutableStateOf<MediaPlayer?>(null) }
    var previewTitle by remember { mutableStateOf("") }

    DisposableEffect(Unit) {
        onDispose {
            runCatching { player?.stop() }
            runCatching { player?.release() }
            player = null
        }
    }

    val search: () -> Unit = {
        scope.launch {
            searching = true
            status = "Mencari katalog audio..."
            try {
                tracks = withContext(Dispatchers.IO) { PbsOnlineAdzanCatalog.search(query) }
                status = if (tracks.isEmpty())
                    "Tidak ada audio berlisensi terbuka yang cocok. Coba kata kunci Adhan, Adzan, atau Azan."
                else "Menampilkan " + tracks.size + " rekaman. Periksa pencipta dan lisensi sebelum digunakan."
            } catch (e: Exception) {
                status = "Pencarian katalog gagal: " + (e.message ?: "koneksi tidak tersedia")
            } finally {
                searching = false
            }
        }
    }

    fun preview(track: PbsOnlineAdzanTrack) {
        runCatching { player?.stop() }
        runCatching { player?.release() }
        player = null
        previewTitle = track.title
        status = "Memuat preview: " + track.title
        try {
            val mp = MediaPlayer()
            player = mp
            mp.setOnPreparedListener {
                it.start()
                status = "Preview berjalan: " + track.title
            }
            mp.setOnCompletionListener {
                previewTitle = ""
                status = "Preview selesai."
            }
            mp.setOnErrorListener { _, what, extra ->
                previewTitle = ""
                status = "Preview gagal diputar (" + what + "/" + extra + ")."
                true
            }
            mp.setDataSource(track.downloadUrl)
            mp.prepareAsync()
        } catch (e: Exception) {
            previewTitle = ""
            status = "Preview gagal: " + (e.message ?: "audio tidak dapat diputar")
        }
    }

    LaunchedEffect(Unit) { search() }

    Dialog(onDismissRequest = { if (busyUrl.isBlank()) onDismiss() },
        properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(Modifier.fillMaxWidth(0.97f).heightIn(max = 760.dp),
            shape = MaterialTheme.shapes.extraLarge, color = MaterialTheme.colorScheme.surface, tonalElevation = 8.dp) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(if (subuh) "Katalog Suara Subuh" else "Katalog Suara Adzan",
                            style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text("Wikimedia Commons · audio berlisensi terbuka", style = MaterialTheme.typography.bodySmall)
                    }
                    TextButton(enabled = busyUrl.isBlank(), onClick = onDismiss) { Text("Tutup") }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    OutlinedTextField(query, { query = it }, Modifier.weight(1f), singleLine = true,
                        label = { Text("Cari Adhan / Adzan / Azan") })
                    Button(enabled = !searching && query.isNotBlank() && busyUrl.isBlank(), onClick = search) {
                        if (searching) CircularProgressIndicator(Modifier.size(16.dp), strokeWidth = 2.dp)
                        else Text("Cari")
                    }
                }
                if (status.isNotBlank()) Text(status, style = MaterialTheme.typography.bodySmall)
                Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    tracks.forEach { track ->
                        Surface(color = MaterialTheme.colorScheme.surfaceVariant,
                            shape = MaterialTheme.shapes.medium, modifier = Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                                Text(track.title, fontWeight = FontWeight.SemiBold)
                                Text("Pencipta: " + track.artist, style = MaterialTheme.typography.bodySmall)
                                Text("Lisensi: " + track.license, style = MaterialTheme.typography.bodySmall)
                                Text(track.mime + " · " + String.format(Locale.US, "%.2f MB", track.sizeBytes / 1048576.0),
                                    style = MaterialTheme.typography.bodySmall)
                                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    TextButton(enabled = busyUrl.isBlank(), onClick = {
                                        if (previewTitle == track.title) {
                                            runCatching { player?.stop() }
                                            previewTitle = ""
                                            status = "Preview dihentikan."
                                        } else preview(track)
                                    }) { Text(if (previewTitle == track.title) "Stop preview" else "Preview") }
                                    Button(enabled = busyUrl.isBlank(), onClick = {
                                        scope.launch {
                                            busyUrl = track.downloadUrl
                                            status = "Mengunduh audio dan menyiapkan sinkronisasi ke TV..."
                                            try {
                                                val bytes = withContext(Dispatchers.IO) { PbsOnlineAdzanCatalog.download(track) }
                                                runCatching { player?.stop() }
                                                runCatching { player?.release() }
                                                player = null
                                                onUse(subuh, bytes, track.attribution()) { ok, message ->
                                                    busyUrl = ""
                                                    status = message
                                                    if (ok) onDismiss()
                                                }
                                            } catch (e: Exception) {
                                                busyUrl = ""
                                                status = "Unduh/sinkronisasi gagal: " + (e.message ?: "error")
                                            }
                                        }
                                    }) {
                                        if (busyUrl == track.downloadUrl) CircularProgressIndicator(Modifier.size(16.dp), strokeWidth = 2.dp)
                                        else Text(if (subuh) "Pakai untuk Subuh" else "Pakai & Sync ke TV")
                                    }
                                }
                            }
                        }
                    }
                }
                Text("Audio disalin tanpa perubahan. Bukti sumber dan lisensi ikut dikirim ke TV.",
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}
'''
if "private fun verifyGeminiApiKey(key: String)" not in s:
    raise RuntimeError("Gemini verifier missing from settings sheet")
if "private fun OnlineAdzanLibraryDialog(" not in s:
    s = s.rstrip() + online_ui + "\n"
sheet.write_text(s)

# ---------------------------------------------------------------------------
# 6) Route the online-audio callback through HomeScreen -> LookSheet -> dialog.
# ---------------------------------------------------------------------------
home = FEATURE / "HomeScreen.kt"
old = '''    onPickAdzan: (Boolean, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Pemilih audio belum tersedia.") },
) {'''
new = '''    onPickAdzan: (Boolean, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Pemilih audio belum tersedia.") },
    onUseOnlineAdzan: (Boolean, ByteArray, String, (Boolean, String) -> Unit) -> Unit = { _, _, _, done -> done(false, "Katalog online belum tersedia.") },
) {'''
if old in home.read_text():
    once(home, old, new, "HomeScreen online adzan callback parameter")
elif "onUseOnlineAdzan:" not in home.read_text():
    raise RuntimeError("HomeScreen online callback parameter anchor mismatch")

old = '''        pbsTvSettings, geminiApiKeyPresent, onSavePbsTvSettings, onSaveGeminiApiKey, onPickAdzan,
    )'''
new = '''        pbsTvSettings, geminiApiKeyPresent, onSavePbsTvSettings, onSaveGeminiApiKey, onPickAdzan, onUseOnlineAdzan,
    )'''
if old in home.read_text():
    once(home, old, new, "HomeScreen forwards online adzan callback")
elif "onPickAdzan, onUseOnlineAdzan" not in home.read_text():
    raise RuntimeError("HomeScreen LookSheet callback forwarding anchor mismatch")

look = FEATURE / "LookSheet.kt"
old = '''    onPickAdzan: (Boolean, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Pemilih audio belum tersedia.") },
) {'''
new = '''    onPickAdzan: (Boolean, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Pemilih audio belum tersedia.") },
    onUseOnlineAdzan: (Boolean, ByteArray, String, (Boolean, String) -> Unit) -> Unit = { _, _, _, done -> done(false, "Katalog online belum tersedia.") },
) {'''
if old in look.read_text():
    once(look, old, new, "LookSheet online adzan callback parameter")
elif "onUseOnlineAdzan:" not in look.read_text():
    raise RuntimeError("LookSheet online callback parameter anchor mismatch")

old = '''        onPickAdzan = onPickAdzan,
        onDismiss = { pbsTvSettingsOpen = false },'''
new = '''        onPickAdzan = onPickAdzan,
        onUseOnlineAdzan = onUseOnlineAdzan,
        onDismiss = { pbsTvSettingsOpen = false },'''
if old in look.read_text():
    once(look, old, new, "LookSheet forwards online adzan callback")
elif "onUseOnlineAdzan = onUseOnlineAdzan" not in look.read_text():
    raise RuntimeError("LookSheet PbsTvSettingsSheet callback anchor mismatch")

# ---------------------------------------------------------------------------
# 7) AppRoot: ask Android for foreground location on first launch after each
# version update, route Commons audio to the existing verified ThemeProvider,
# and store the source/license receipt beside the audio on the TV.
# ---------------------------------------------------------------------------
root = APP / "AppRoot.kt"
s = root.read_text()
for item in ["import android.content.Context\n", "import android.content.pm.PackageManager\n"]:
    if item not in s:
        anchor = "package tv.cleanyour.app\n"
        if anchor not in s:
            raise RuntimeError("AppRoot package anchor missing")
        s = s.replace(anchor, anchor + "\n" + item, 1)

old = '''    val scope = rememberCoroutineScope()
    var pixabayApiKey by remember(context) { mutableStateOf(PixabayKeyVault.read(context)) }'''
new = '''    val scope = rememberCoroutineScope()
    val pbsLocationPermissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { grants ->
        val granted = grants[Manifest.permission.ACCESS_FINE_LOCATION] == true ||
            grants[Manifest.permission.ACCESS_COARSE_LOCATION] == true
        android.util.Log.i("PBSLocation", if (granted) "foreground location permission granted" else "foreground location permission not granted")
    }
    LaunchedEffect(context) {
        val versionInfo = context.packageManager.getPackageInfo(context.packageName, 0)
        val currentVersion = if (Build.VERSION.SDK_INT >= 28) versionInfo.longVersionCode else versionInfo.versionCode.toLong()
        val prefs = context.getSharedPreferences("pbs_location_permission", Context.MODE_PRIVATE)
        val promptedVersion = prefs.getLong("last_prompted_version", -1L)
        if (currentVersion > promptedVersion) {
            prefs.edit().putLong("last_prompted_version", currentVersion).apply()
            val fine = context.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
            val coarse = context.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
            if (!fine && !coarse) {
                pbsLocationPermissionLauncher.launch(arrayOf(
                    Manifest.permission.ACCESS_COARSE_LOCATION,
                    Manifest.permission.ACCESS_FINE_LOCATION
                ))
            }
        }
    }
    var pixabayApiKey by remember(context) { mutableStateOf(PixabayKeyVault.read(context)) }'''

if old in s:
    s = s.replace(old, new, 1)
elif "pbsLocationPermissionLauncher" not in s:
    raise RuntimeError("AppRoot first-run location permission insertion anchor mismatch")

old = '''                        onPickAdzan = { subuh, done ->
                            pendingAdzanRequest = key.tvId to subuh
                            pendingAdzanDone = done
                            pickAdzanAudio.launch(arrayOf("audio/*"))
                        })'''
new = '''                        onPickAdzan = { subuh, done ->
                            pendingAdzanRequest = key.tvId to subuh
                            pendingAdzanDone = done
                            pickAdzanAudio.launch(arrayOf("audio/*"))
                        },
                        onUseOnlineAdzan = { subuh, bytes, attribution, done ->
                            scope.launch {
                                val result = runCatching {
                                    uploadPbsAdzanFile(graph, TvId(key.tvId), subuh, bytes, attribution)
                                }
                                done(result.isSuccess, if (result.isSuccess)
                                    "Audio online berhasil disinkronkan ke TV. Sumber dan lisensi ikut disimpan."
                                else "Sinkronisasi audio online gagal: " +
                                    (result.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
                            }
                        })'''
if old in s:
    s = s.replace(old, new, 1)
elif "onUseOnlineAdzan = { subuh, bytes, attribution, done ->" not in s:
    raise RuntimeError("AppRoot online adzan callback anchor mismatch")

old = '''    val allowedProviderPath = providerPath == "adzan.mp3" || providerPath == "adzan_subuh.mp3" ||
        providerPath == "pbs-wallpapers/pbs-manager-settings.json" ||'''
new = '''    val allowedProviderPath = providerPath == "adzan.mp3" || providerPath == "adzan_subuh.mp3" ||
        providerPath == "adzan_source.txt" || providerPath == "adzan_subuh_source.txt" ||
        providerPath == "pbs-wallpapers/pbs-manager-settings.json" ||'''
if old in s:
    s = s.replace(old, new, 1)
elif '"adzan_source.txt"' not in s:
    raise RuntimeError("AppRoot ThemeProvider path allow-list anchor mismatch")

old = '''private suspend fun uploadPbsAdzanFile(graph: AppGraph, tvId: TvId, subuh: Boolean, bytes: ByteArray) {
    require(bytes.size in (32 * 1024)..(15 * 1024 * 1024)) { "Ukuran MP3 harus 32 KB sampai 15 MB." }
    val fileName = if (subuh) "adzan_subuh.mp3" else "adzan.mp3"
    val session = pbsTvSession(graph, tvId)
    val hold = session.hold()
    try {
        writePbsWallpaperViaThemeProvider(graph, session, fileName, bytes, providerPath = fileName)
    } finally { hold.close() }
}'''
new = '''private suspend fun uploadPbsAdzanFile(
    graph: AppGraph,
    tvId: TvId,
    subuh: Boolean,
    bytes: ByteArray,
    sourceText: String? = null,
) {
    require(bytes.size in (32 * 1024)..(15 * 1024 * 1024)) { "Ukuran audio harus 32 KB sampai 15 MB." }
    val fileName = if (subuh) "adzan_subuh.mp3" else "adzan.mp3"
    val sourceFile = if (subuh) "adzan_subuh_source.txt" else "adzan_source.txt"
    val receipt = sourceText?.trim()?.take(4000)?.takeIf { it.isNotBlank() }
        ?: "Source: Local audio file selected in PBS CleanYourTV Manager."
    val session = pbsTvSession(graph, tvId)
    val hold = session.hold()
    try {
        writePbsWallpaperViaThemeProvider(graph, session, fileName, bytes, providerPath = fileName)
        writePbsWallpaperViaThemeProvider(graph, session, sourceFile,
            receipt.toByteArray(Charsets.UTF_8), providerPath = sourceFile)
    } finally { hold.close() }
}'''
if old in s:
    s = s.replace(old, new, 1)
elif "sourceFile = if (subuh) \"adzan_subuh_source.txt\"" not in s:
    raise RuntimeError("AppRoot adzan upload helper anchor mismatch")
root.write_text(s)

# The settings sheet uses rememberLauncherForActivityResult for the phone GPS
# permission prompt. The app module already has this alias, but the feature module
# needs it on its own compile classpath. ModuleRules permits androidx.* in features.
feature_gradle = FEATURE_GRADLE.read_text()
activity_dependency = "    implementation(libs.androidx.activity.compose)"
if activity_dependency not in feature_gradle:
    anchor = "dependencies {\n"
    if feature_gradle.count(anchor) != 1:
        raise RuntimeError("feature:launcher dependency block anchor mismatch")
    feature_gradle = feature_gradle.replace(anchor, anchor + activity_dependency + "\n", 1)
    FEATURE_GRADLE.write_text(feature_gradle)

# ---------------------------------------------------------------------------
# 8) Version and static integration gates.
# ---------------------------------------------------------------------------
gradle = APP_GRADLE.read_text()
gradle, n1 = re.subn(r"versionCode\s*=\s*(?:30|42)\b", "versionCode = 43", gradle, count=1)
gradle, n2 = re.subn(r'versionName\s*=\s*"(?:0\.4\.8|1\.0\.12)"', 'versionName = "1.0.13"', gradle, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager version bump mismatch: code={n1}, name={n2}")
APP_GRADLE.write_text(gradle)

checks = {
    "Activity Result API dependency is present in launcher feature": "implementation(libs.androidx.activity.compose)" in FEATURE_GRADLE.read_text(),
    "Manager manifest requests foreground GPS permissions": all(x in APP_MANIFEST.read_text() for x in ("ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION")),
    "Install/update permission prompt is version-scoped": "pbsLocationPermissionLauncher" in root.read_text() and "last_prompted_version" in root.read_text(),
    "Phone GPS provider has timeout and network/GPS support": all(x in (FEATURE / "PbsPhoneLocation.kt").read_text() for x in ("NETWORK_PROVIDER", "GPS_PROVIDER", "20_000L")),
    "GPS button and automatic coordinate fill exist": all(x in sheet.read_text() for x in ("Ambil GPS HP", "prayerLat = String.format", "prayerLon = String.format")),
    "Gemini AQ key accepted by UI and encrypted vault": all(x in (FEATURE / "PbsTvSettingsSheet.kt").read_text() for x in ("[A-Za-z0-9._-]{20,512}", "x-goog-api-key")) and "[A-Za-z0-9._-]{20,512}" in vault.read_text(),
    "Commons audio catalog validates license and MIME": all(x in (FEATURE / "PbsOnlineAdzanCatalog.kt").read_text() for x in ("LicenseShortName", "audio/ogg", "PUBLIC DOMAIN", "MAX_BYTES")),
    "Online audio dialog has preview and sync": all(x in sheet.read_text() for x in ("MediaPlayer", "Preview", "Pakai & Sync ke TV", "onUseOnlineAdzan")),
    "Online audio callback reaches verified TV transfer": "onUseOnlineAdzan = { subuh, bytes, attribution, done ->" in root.read_text() and "adzan_subuh_source.txt" in root.read_text(),
    "Manager version 1.0.13 / code 43": 'versionCode = 43' in APP_GRADLE.read_text() and 'versionName = "1.0.13"' in APP_GRADLE.read_text(),
}
for name, ok in checks.items():
    print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()):
    raise SystemExit(1)
print("PBS CleanYourTV v1.0.13 Manager AQ-key, phone GPS and online adzan patch applied.")
