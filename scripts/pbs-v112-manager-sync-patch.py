from pathlib import Path

ROOT = Path(".")
APP = ROOT / "app/src/main/kotlin/tv/cleanyour/app"

vault = r'''package tv.cleanyour.app

import android.content.Context
import tv.cleanyour.feature.launcher.PbsTvSettings

internal object PbsTvSettingsVault {
    private const val PREFS = "pbs_tv_settings"

    fun read(context: Context): PbsTvSettings {
        val p = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        return PbsTvSettings(
            showFootball = p.getBoolean("show_football", true),
            teamId = p.getString("team_id", "") ?: "",
            teamName = p.getString("team_name", "") ?: "",
            teamLeague = p.getString("team_league", "") ?: "",
            footballSource = p.getString("football_source", "fotmob") ?: "fotmob",
            showPrayer = p.getBoolean("show_prayer", true),
            prayerName = p.getString("prayer_name", "") ?: "",
            prayerLat = p.getString("prayer_lat", "") ?: "",
            prayerLon = p.getString("prayer_lon", "") ?: "",
            prayerElev = p.getString("prayer_elev", "0") ?: "0",
            prayerOffsets = List(5) { p.getString("prayer_offset_" + it, "0") ?: "0" },
            adzanMode = p.getInt("adzan_mode", 0).coerceIn(0, 3),
            adzanEnabled = List(5) { p.getBoolean("adzan_prayer_" + it, true) },
        )
    }

    fun write(context: Context, value: PbsTvSettings) {
        val e = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
            .putBoolean("show_football", value.showFootball)
            .putString("team_id", value.teamId)
            .putString("team_name", value.teamName)
            .putString("team_league", value.teamLeague)
            .putString("football_source", value.footballSource)
            .putBoolean("show_prayer", value.showPrayer)
            .putString("prayer_name", value.prayerName)
            .putString("prayer_lat", value.prayerLat)
            .putString("prayer_lon", value.prayerLon)
            .putString("prayer_elev", value.prayerElev)
            .putInt("adzan_mode", value.adzanMode.coerceIn(0, 3))
        for (i in 0 until 5) {
            e.putString("prayer_offset_" + i, value.prayerOffsets.getOrNull(i) ?: "0")
            e.putBoolean("adzan_prayer_" + i, value.adzanEnabled.getOrNull(i) ?: true)
        }
        if (!e.commit()) throw IllegalStateException("Gagal menyimpan pengaturan TV di Manager.")
    }
}
'''
p = APP / "PbsTvSettingsVault.kt"
if p.exists(): raise RuntimeError("PbsTvSettingsVault.kt already exists")
p.write_text(vault)

gemini_vault = r'''package tv.cleanyour.app

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** AES/GCM encrypted Gemini key stored with an Android Keystore-backed key on the Manager phone. */
internal object GeminiKeyVault {
    private const val PREFS = "pbs_secure_gemini_settings"
    private const val VALUE = "gemini_api_key_ciphertext"
    private const val MODEL = "gemini_model"
    private const val ALIAS = "pbs_manager_gemini_api_key_v1"

    fun read(context: Context): String = runCatching {
        val encoded = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(VALUE, null) ?: return ""
        val packed = Base64.decode(encoded, Base64.NO_WRAP)
        if (packed.size <= 12) return ""
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, packed.copyOfRange(0, 12)))
        String(cipher.doFinal(packed.copyOfRange(12, packed.size)), Charsets.UTF_8)
    }.onFailure { android.util.Log.w("PBSGeminiVault", "Could not decrypt saved Gemini key", it) }.getOrDefault("")

    fun readModel(context: Context): String =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(MODEL, "gemini-2.5-flash") ?: "gemini-2.5-flash"

    fun write(context: Context, value: String, model: String) {
        require(value.matches(Regex("[A-Za-z0-9_-]{20,256}"))) { "Format Gemini API key tidak valid." }
        require(model.matches(Regex("gemini-[A-Za-z0-9.\\-]{3,80}"))) { "Model Gemini tidak valid." }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key())
        val packed = cipher.iv + cipher.doFinal(value.trim().toByteArray(Charsets.UTF_8))
        val ok = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
            .putString(VALUE, Base64.encodeToString(packed, Base64.NO_WRAP))
            .putString(MODEL, model).commit()
        if (!ok) throw IllegalStateException("Gagal menyimpan Gemini API key secara terenkripsi.")
    }

    fun clear(context: Context) {
        if (!context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().remove(VALUE).remove(MODEL).commit())
            throw IllegalStateException("Gagal menghapus Gemini API key.")
    }

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(KeyGenParameterSpec.Builder(ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setRandomizedEncryptionRequired(true).build())
        return generator.generateKey()
    }
}
'''
p = APP / "GeminiKeyVault.kt"
if p.exists(): raise RuntimeError("GeminiKeyVault.kt already exists")
p.write_text(gemini_vault)

# Wire vaults, audio picker and TV sync to the paired ADB session.
p = APP / "AppRoot.kt"
s = p.read_text()

imports = [
    ("import tv.cleanyour.feature.launcher.PbsTvSettings\n", "import tv.cleanyour.feature.launcher.HomeScreen\n"),
    ("import org.json.JSONObject\nimport java.io.ByteArrayOutputStream\nimport java.util.UUID\n", "import kotlinx.coroutines.withContext\n"),
]
for addition, anchor in imports:
    if addition.strip().splitlines()[0] not in s:
        if anchor not in s: raise RuntimeError("AppRoot import anchor missing: " + anchor)
        s = s.replace(anchor, addition + anchor, 1)

old = '''    val scope = rememberCoroutineScope()
    var pixabayApiKey by remember(context) { mutableStateOf(PixabayKeyVault.read(context)) }
'''
new = '''    val scope = rememberCoroutineScope()
    var pixabayApiKey by remember(context) { mutableStateOf(PixabayKeyVault.read(context)) }
    var pbsTvSettings by remember(context) { mutableStateOf(PbsTvSettingsVault.read(context)) }
    var geminiApiKey by remember(context) { mutableStateOf(GeminiKeyVault.read(context)) }
    var pendingAdzanRequest by remember { mutableStateOf<Pair<String, Boolean>?>(null) }
    var pendingAdzanDone by remember { mutableStateOf<((Boolean, String) -> Unit)?>(null) }
    val pickAdzanAudio = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        val request = pendingAdzanRequest
        val done = pendingAdzanDone
        pendingAdzanRequest = null
        pendingAdzanDone = null
        if (uri == null || request == null) {
            done?.invoke(false, "Pemilihan file audio dibatalkan.")
        } else {
            scope.launch {
                val result = runCatching {
                    val mime = context.contentResolver.getType(uri).orEmpty()
                    require(mime == "audio/mpeg" || mime == "audio/mp3" || mime == "audio/x-mpeg" ||
                        uri.lastPathSegment.orEmpty().lowercase().endsWith(".mp3")) {
                        "Pilih file audio MP3."
                    }
                    val bytes = withContext(Dispatchers.IO) {
                        val out = ByteArrayOutputStream()
                        context.contentResolver.openInputStream(uri)?.use { input ->
                            val buffer = ByteArray(16384)
                            var total = 0
                            while (true) {
                                val n = input.read(buffer)
                                if (n < 0) break
                                total += n
                                require(total <= 15 * 1024 * 1024) { "File MP3 melebihi 15 MB." }
                                out.write(buffer, 0, n)
                            }
                        } ?: throw IllegalStateException("File audio tidak dapat dibaca.")
                        out.toByteArray()
                    }
                    require(bytes.size >= 32 * 1024) { "File MP3 kosong atau terlalu kecil." }
                    uploadPbsAdzanFile(graph, TvId(request.first), request.second, bytes)
                }
                done?.invoke(result.isSuccess, if (result.isSuccess)
                    "Suara adzan berhasil dikirim dan diverifikasi di TV."
                else "Upload suara adzan gagal: " + (result.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
            }
        }
    }
'''
if s.count(old) != 1: raise RuntimeError("AppRoot Manager state insertion anchor mismatch")
s = s.replace(old, new, 1)

# Extend the HomeScreen call with PBS settings persistence, Gemini key sync, and MP3 upload.
old = '''                        onApplyWallpaper = { bytes, fileName, attribution, done ->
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
'''
new = '''                        onApplyWallpaper = { bytes, fileName, attribution, done ->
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
                        },
                        pbsTvSettings = pbsTvSettings,
                        geminiApiKeyPresent = geminiApiKey.isNotBlank(),
                        onSavePbsTvSettings = { value, done ->
                            scope.launch {
                                val result = runCatching {
                                    PbsTvSettingsVault.write(context, value)
                                    pbsTvSettings = value
                                    syncPbsTvSettings(graph, TvId(key.tvId), value,
                                        GeminiKeyVault.read(context), GeminiKeyVault.readModel(context))
                                }
                                done(result.isSuccess, if (result.isSuccess)
                                    "Pengaturan bola, sholat dan adzan berhasil disinkronkan ke TV."
                                else "Pengaturan tersimpan di Manager, tetapi sinkronisasi TV gagal: " +
                                    (result.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
                            }
                        },
                        onSaveGeminiApiKey = { value, model, done ->
                            scope.launch {
                                val result = runCatching {
                                    GeminiKeyVault.write(context, value, model)
                                    geminiApiKey = value
                                    val updated = pbsTvSettings.copy(footballSource = "gemini")
                                    PbsTvSettingsVault.write(context, updated)
                                    pbsTvSettings = updated
                                    syncPbsTvSettings(graph, TvId(key.tvId), updated, value, model)
                                }
                                done(result.isSuccess, if (result.isSuccess)
                                    "Gemini API key valid, terenkripsi di Manager, dan berhasil disinkronkan ke TV (" + model + ")."
                                else "Gemini API key tersimpan terenkripsi di Manager, tetapi sinkronisasi TV gagal: " +
                                    (result.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
                            }
                        },
                        onPickAdzan = { subuh, done ->
                            pendingAdzanRequest = key.tvId to subuh
                            pendingAdzanDone = done
                            pickAdzanAudio.launch(arrayOf("audio/*"))
                        })
'''
if s.count(old) != 1: raise RuntimeError("AppRoot HomeScreen wallpaper callback anchor mismatch")
s = s.replace(old, new, 1)

# Add a provider path parameter to the existing verified ThemeProvider writer.
old = '''    verifyAfterWrite: Boolean = true,
) {
'''
new = '''    verifyAfterWrite: Boolean = true,
    providerPath: String = "pbs-wallpapers/" + fileName,
) {
'''
if s.count(old) != 1: raise RuntimeError("ThemeProvider writer signature anchor mismatch")
s = s.replace(old, new, 1)
old = '''    val uri = "content://com.gathin.tvhome.theme/pbs-wallpapers/" + fileName
'''
new = '''    val allowedProviderPath = providerPath == "adzan.mp3" || providerPath == "adzan_subuh.mp3" ||
        providerPath == "pbs-wallpapers/pbs-manager-settings.json" ||
        providerPath == "pbs-wallpapers/pbs-manager-settings-ack.txt" ||
        providerPath.matches(Regex("^pbs-wallpapers/[A-Za-z0-9][A-Za-z0-9._-]{0,63}(\\\\.license\\\\.txt)?$"))
    require(allowedProviderPath) { "Path ThemeProvider tidak diizinkan." }
    val uri = "content://com.gathin.tvhome.theme/" + providerPath
'''
if s.count(old) != 1: raise RuntimeError("ThemeProvider URI anchor mismatch")
s = s.replace(old, new, 1)

helpers = r'''

@OptIn(RawShell::class)
private suspend fun syncPbsTvSettings(
    graph: AppGraph,
    tvId: TvId,
    settings: PbsTvSettings,
    geminiKey: String,
    geminiModel: String,
) {
    require(settings.footballSource == "fotmob" || settings.footballSource == "gemini") { "Sumber bola tidak valid." }
    require(settings.adzanMode in 0..3) { "Mode adzan tidak valid." }
    if (settings.footballSource == "gemini") require(geminiKey.isNotBlank()) { "Masukkan Gemini API Key terlebih dahulu." }

    val requestId = UUID.randomUUID().toString()
    val json = JSONObject()
        .put("request_id", requestId)
        .put("show_football", settings.showFootball)
        .put("show_prayer", settings.showPrayer)
        .put("football_source", settings.footballSource)
        .put("adzan_mode", settings.adzanMode)
    if (settings.teamId.isNotBlank()) json.put("team_id", settings.teamId.trim())
    if (settings.teamName.isNotBlank()) json.put("team_name", settings.teamName.trim())
    if (settings.teamLeague.isNotBlank()) json.put("team_league", settings.teamLeague.trim())
    if (geminiKey.isNotBlank()) json.put("gemini_key", geminiKey)
    if (geminiModel.isNotBlank()) json.put("gemini_model", geminiModel)

    val name = settings.prayerName.trim()
    val latText = settings.prayerLat.trim()
    val lonText = settings.prayerLon.trim()
    require(latText.isEmpty() == lonText.isEmpty()) { "Latitude dan longitude harus diisi bersama." }
    if (latText.isNotEmpty()) {
        val lat = latText.toDoubleOrNull() ?: throw IllegalArgumentException("Latitude tidak valid.")
        val lon = lonText.toDoubleOrNull() ?: throw IllegalArgumentException("Longitude tidak valid.")
        val elev = settings.prayerElev.toDoubleOrNull() ?: 0.0
        require(lat in -90.0..90.0 && lon in -180.0..180.0 && elev in -500.0..9000.0) { "Koordinat atau elevasi lokasi sholat di luar rentang." }
        json.put("prayer_lat", lat).put("prayer_lon", lon).put("prayer_elev", elev)
    }
    if (name.isNotEmpty()) json.put("prayer_name", name)
    for (i in 0 until 5) {
        val offset = settings.prayerOffsets.getOrNull(i)?.toIntOrNull() ?: 0
        require(offset in -30..30) { "Koreksi waktu sholat maksimal +/-30 menit." }
        json.put("prayer_offset_" + i, offset)
        json.put("adzan_prayer_" + i, settings.adzanEnabled.getOrNull(i) ?: true)
    }
    val bytes = json.toString().toByteArray(Charsets.UTF_8)
    require(bytes.size <= 64 * 1024) { "Paket pengaturan terlalu besar." }

    val session = pbsTvSession(graph, tvId)
    val hold = session.hold()
    val ackUri = "content://com.gathin.tvhome.theme/pbs-wallpapers/pbs-manager-settings-ack.txt"
    try {
        runCatching {
            session.exec(ShellLine("content delete --uri " + ackUri),
                ExecSpec(timeoutMs = 10000, idleTimeoutMs = 5000, stdoutCap = 1024, stderrCap = 1024,
                    retry = RetryClass.IDEMPOTENT_WRITE))
        }
        writePbsWallpaperViaThemeProvider(graph, session, "pbs-manager-settings.json", bytes,
            providerPath = "pbs-wallpapers/pbs-manager-settings.json")
        val broadcast = session.exec(
            ShellLine("am broadcast -a com.gathin.tvhome.PBS_MANAGER_SETTINGS -n com.gathin.tvhome/.PbsManagerSettingsReceiver"),
            ExecSpec(timeoutMs = 30000, idleTimeoutMs = 10000, stdoutCap = 4096, stderrCap = 4096,
                retry = RetryClass.IDEMPOTENT_WRITE))
        if (broadcast.exit != 0) throw IllegalStateException("Launcher tidak menerima perintah sinkronisasi: " +
            (broadcast.stdout + " " + broadcast.stderr).trim().take(300))
        var acknowledged = false
        for (attempt in 0 until 20) {
            delay(500)
            val check = runCatching {
                session.exec(ShellLine("content read --uri " + ackUri),
                    ExecSpec(timeoutMs = 8000, idleTimeoutMs = 4000, stdoutCap = 1024, stderrCap = 1024,
                        retry = RetryClass.IDEMPOTENT_READ))
            }.getOrNull()
            if (check != null && check.exit == 0 && check.stdout.trim() == requestId) {
                acknowledged = true
                break
            }
        }
        if (!acknowledged) throw IllegalStateException("Launcher belum mengonfirmasi penyimpanan pengaturan.")
    } finally { hold.close() }
}

@OptIn(RawShell::class)
private suspend fun uploadPbsAdzanFile(graph: AppGraph, tvId: TvId, subuh: Boolean, bytes: ByteArray) {
    require(bytes.size in (32 * 1024)..(15 * 1024 * 1024)) { "Ukuran MP3 harus 32 KB sampai 15 MB." }
    val fileName = if (subuh) "adzan_subuh.mp3" else "adzan.mp3"
    val session = pbsTvSession(graph, tvId)
    val hold = session.hold()
    try {
        writePbsWallpaperViaThemeProvider(graph, session, fileName, bytes, providerPath = fileName)
    } finally { hold.close() }
}
'''
if "private suspend fun syncPbsTvSettings(" not in s:
    s = s.rstrip() + helpers + "\n"
p.write_text(s)

# Final static wiring gates.
root = p.read_text()
home_call = root[root.find("HomeScreen(state"):root.find("HomeScreen(state") + 10000]
checks = {
    "Manager persists settings locally": (APP / "PbsTvSettingsVault.kt").is_file() and "PbsTvSettingsVault.write" in root,
    "Gemini API key uses encrypted Android Keystore": (APP / "GeminiKeyVault.kt").is_file() and "AndroidKeyStore" in (APP / "GeminiKeyVault.kt").read_text(),
    "Manager sends settings through protected Launcher receiver": "PBS_MANAGER_SETTINGS" in root and "pbs-manager-settings.json" in root,
    "Manager waits for settings acknowledgement": "pbs-manager-settings-ack.txt" in root and "check.stdout.trim() == requestId" in root,
    "Manager can upload both adzan MP3 files": "uploadPbsAdzanFile" in root and "adzan_subuh.mp3" in root,
    "HomeScreen receives all new callbacks": all(x in home_call for x in ("onSavePbsTvSettings", "onSaveGeminiApiKey", "onPickAdzan")),
}
for name, ok in checks.items(): print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()): raise SystemExit(1)
print("PBS CleanYourTV v1.0.12 Manager ADB sync and encrypted Gemini vault patch applied.")
