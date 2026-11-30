from pathlib import Path

ROOT = Path(".")
FEATURE = ROOT / "feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher"
DESIGN = ROOT / "ui/design/src/main/kotlin/tv/cleanyour/ui/design/component"

def once(path, old, new, label):
    s = path.read_text()
    if s.count(old) != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {s.count(old)}")
    path.write_text(s.replace(old, new, 1))

model = r'''package tv.cleanyour.feature.launcher

/** Settings edited on the phone and committed to the paired TV Launcher over ADB. */
data class PbsTvSettings(
    val showFootball: Boolean = true,
    val teamId: String = "",
    val teamName: String = "",
    val teamLeague: String = "",
    val footballSource: String = "fotmob",
    val showPrayer: Boolean = true,
    val prayerName: String = "",
    val prayerLat: String = "",
    val prayerLon: String = "",
    val prayerElev: String = "0",
    val prayerOffsets: List<String> = List(5) { "0" },
    val adzanMode: Int = 0,
    val adzanEnabled: List<Boolean> = List(5) { true },
)
'''
p = FEATURE / "PbsTvSettings.kt"
if p.exists(): raise RuntimeError("PbsTvSettings.kt already exists")
p.write_text(model)

sheet = r'''package tv.cleanyour.feature.launcher

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.util.regex.Pattern

private data class FotMobTeam(val id: String, val name: String, val league: String)

@Composable
internal fun PbsTvSettingsSheet(
    current: PbsTvSettings,
    geminiKeyPresent: Boolean,
    onSave: (PbsTvSettings, (Boolean, String) -> Unit) -> Unit,
    onManageGeminiKey: () -> Unit,
    onPickAdzan: (Boolean, (Boolean, String) -> Unit) -> Unit,
    onDismiss: () -> Unit,
) {
    var draft by remember(current) { mutableStateOf(current) }
    var teamQuery by remember(current) { mutableStateOf(current.teamName) }
    var teams by remember { mutableStateOf<List<FotMobTeam>>(emptyList()) }
    var searching by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("") }
    var audioStatus by remember { mutableStateOf("") }
    val scope = rememberCoroutineScope()
    val prayers = listOf("Subuh", "Dzuhur", "Ashar", "Maghrib", "Isya")
    val modes = listOf("Mati", "Banner saja", "Banner + nada", "Banner + suara adzan")

    Dialog(onDismissRequest = { if (!busy) onDismiss() },
        properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(Modifier.fillMaxWidth(0.97f).heightIn(max = 820.dp),
            shape = MaterialTheme.shapes.extraLarge, color = MaterialTheme.colorScheme.surface, tonalElevation = 8.dp) {
            Column(Modifier.padding(16.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("Pengaturan TV", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text("Bola, jadwal sholat, dan pengingat adzan", style = MaterialTheme.typography.bodySmall)
                    }
                    TextButton(enabled = !busy, onClick = onDismiss) { Text("Tutup") }
                }
                Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("JADWAL BOLA", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan kartu bola", Modifier.weight(1f))
                        Switch(draft.showFootball, { draft = draft.copy(showFootball = it) })
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        OutlinedTextField(teamQuery, { teamQuery = it }, Modifier.weight(1f), singleLine = true,
                            label = { Text("Cari tim favorit") })
                        Button(enabled = !searching && teamQuery.trim().length >= 2, onClick = {
                            scope.launch {
                                searching = true
                                status = "Mencari tim di FotMob..."
                                try {
                                    teams = withContext(Dispatchers.IO) { searchFotMobTeams(teamQuery.trim()) }
                                    status = if (teams.isEmpty()) "Tim tidak ditemukan." else "Pilih tim dari hasil pencarian."
                                } catch (e: Exception) { status = "Pencarian tim gagal: " + (e.message ?: "error") }
                                finally { searching = false }
                            }
                        }) { if (searching) CircularProgressIndicator(Modifier.size(16.dp), strokeWidth = 2.dp) else Text("Cari") }
                    }
                    if (teams.isNotEmpty()) {
                        Column(Modifier.fillMaxWidth().heightIn(max = 140.dp).verticalScroll(rememberScrollState())) {
                            teams.take(20).forEach { t ->
                                TextButton(onClick = {
                                    draft = draft.copy(teamId = t.id, teamName = t.name, teamLeague = t.league)
                                    teamQuery = t.name
                                    teams = emptyList()
                                    status = "Tim dipilih: " + t.name
                                }, modifier = Modifier.fillMaxWidth()) {
                                    Column(Modifier.fillMaxWidth()) {
                                        Text(t.name)
                                        if (t.league.isNotBlank()) Text(t.league, style = MaterialTheme.typography.bodySmall)
                                    }
                                }
                            }
                        }
                    }
                    if (draft.teamName.isNotBlank()) Text("Tim aktif: " + draft.teamName +
                        if (draft.teamLeague.isBlank()) "" else " · " + draft.teamLeague, style = MaterialTheme.typography.bodySmall)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(draft.footballSource == "fotmob", { draft = draft.copy(footballSource = "fotmob") }, label = { Text("FotMob") })
                        FilterChip(draft.footballSource == "gemini", { draft = draft.copy(footballSource = "gemini") }, label = { Text("Gemini AI") })
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("Gemini API Key")
                            Text(if (geminiKeyPresent) "Key tersimpan terenkripsi di Manager" else "Belum ada API key",
                                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        TextButton(onClick = onManageGeminiKey) { Text("Kelola") }
                    }
                    if (draft.footballSource == "gemini" && !geminiKeyPresent)
                        Text("Simpan Gemini API Key terlebih dahulu.", color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodySmall)

                    Spacer(Modifier.height(4.dp))
                    Text("JADWAL SHOLAT", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Tampilkan kartu sholat", Modifier.weight(1f))
                        Switch(draft.showPrayer, { draft = draft.copy(showPrayer = it) })
                    }
                    OutlinedTextField(draft.prayerName, { draft = draft.copy(prayerName = it) },
                        Modifier.fillMaxWidth(), singleLine = true, label = { Text("Nama lokasi") })
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(draft.prayerLat, { draft = draft.copy(prayerLat = it) },
                            Modifier.weight(1f), singleLine = true, label = { Text("Latitude") })
                        OutlinedTextField(draft.prayerLon, { draft = draft.copy(prayerLon = it) },
                            Modifier.weight(1f), singleLine = true, label = { Text("Longitude") })
                    }
                    OutlinedTextField(draft.prayerElev, { draft = draft.copy(prayerElev = it) },
                        Modifier.fillMaxWidth(), singleLine = true, label = { Text("Elevasi (meter)") })
                    Text("Koreksi waktu sholat (maksimal ±30 menit)", style = MaterialTheme.typography.bodySmall)
                    prayers.forEachIndexed { i, label ->
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(label, Modifier.weight(1f))
                            val v = draft.prayerOffsets.getOrNull(i)?.toIntOrNull() ?: 0
                            TextButton(enabled = v > -30, onClick = {
                                val a = draft.prayerOffsets.toMutableList()
                                while (a.size < 5) a.add("0")
                                a[i] = (v - 1).toString()
                                draft = draft.copy(prayerOffsets = a)
                            }) { Text("−") }
                            Text(v.toString(), Modifier.padding(horizontal = 8.dp))
                            TextButton(enabled = v < 30, onClick = {
                                val a = draft.prayerOffsets.toMutableList()
                                while (a.size < 5) a.add("0")
                                a[i] = (v + 1).toString()
                                draft = draft.copy(prayerOffsets = a)
                            }) { Text("+") }
                        }
                    }

                    Spacer(Modifier.height(4.dp))
                    Text("ADZAN & PENGINGAT", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                    Text("Mode pengingat", style = MaterialTheme.typography.bodySmall)
                    modes.forEachIndexed { i, label ->
                        FilterChip(draft.adzanMode == i, { draft = draft.copy(adzanMode = i) }, label = { Text(label) })
                    }
                    Text("Aktifkan pengingat untuk", style = MaterialTheme.typography.bodySmall)
                    Row(horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                        prayers.forEachIndexed { i, label ->
                            FilterChip(draft.adzanEnabled.getOrNull(i) ?: true, {
                                val a = draft.adzanEnabled.toMutableList()
                                while (a.size < 5) a.add(true)
                                a[i] = !a[i]
                                draft = draft.copy(adzanEnabled = a)
                            }, label = { Text(label) })
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        TextButton(enabled = !busy, onClick = { onPickAdzan(false) { _, m -> audioStatus = m } }) { Text("Pilih suara adzan MP3") }
                        TextButton(enabled = !busy, onClick = { onPickAdzan(true) { _, m -> audioStatus = m } }) { Text("Pilih suara Subuh MP3") }
                    }
                    if (audioStatus.isNotBlank()) Text(audioStatus, style = MaterialTheme.typography.bodySmall)
                    Text("File MP3 dikirim ke penyimpanan Launcher TV. Suara Subuh bersifat opsional.",
                        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (status.isNotBlank()) Text(status, Modifier.padding(top = 8.dp), style = MaterialTheme.typography.bodySmall)
                Button(
                    enabled = !busy && !(draft.footballSource == "gemini" && !geminiKeyPresent),
                    modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                    onClick = {
                        val offsets = draft.prayerOffsets.map { it.toIntOrNull() ?: 0 }
                        if (offsets.any { it !in -30..30 }) { status = "Koreksi waktu harus -30 sampai +30 menit."; return@Button }
                        val lat = draft.prayerLat.trim()
                        val lon = draft.prayerLon.trim()
                        if (lat.isNotEmpty() || lon.isNotEmpty()) {
                            val la = lat.toDoubleOrNull()
                            val lo = lon.toDoubleOrNull()
                            if (la == null || lo == null || la !in -90.0..90.0 || lo !in -180.0..180.0) {
                                status = "Latitude dan longitude harus valid dan diisi bersama."; return@Button
                            }
                        }
                        val elev = draft.prayerElev.toDoubleOrNull()
                        if (draft.prayerElev.isNotBlank() && (elev == null || elev !in -500.0..9000.0)) {
                            status = "Elevasi harus -500 sampai 9000 meter."; return@Button
                        }
                        busy = true
                        status = "Menyimpan dan menyinkronkan pengaturan ke TV..."
                        onSave(draft.copy(prayerOffsets = offsets.map { it.toString() })) { ok, message ->
                            busy = false
                            status = message
                            if (ok) onDismiss()
                        }
                    },
                ) { if (busy) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp) else Text("Simpan & Sync ke TV") }
            }
        }
    }
}

@Composable
internal fun GeminiApiKeyDialog(
    keyPresent: Boolean,
    onSave: (String, String, (Boolean, String) -> Unit) -> Unit,
    onDismiss: () -> Unit,
) {
    var key by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf(if (keyPresent) "API key sudah tersimpan. Masukkan key baru untuk menggantinya." else "") }
    val scope = rememberCoroutineScope()
    Dialog(onDismissRequest = { if (!busy) onDismiss() }) {
        Surface(Modifier.fillMaxWidth(0.96f), shape = MaterialTheme.shapes.extraLarge,
            color = MaterialTheme.colorScheme.surface, tonalElevation = 8.dp) {
            Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text("Gemini API Key", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text("Key dienkripsi di Manager, diuji, lalu disinkronkan ke TV untuk sumber Jadwal Bola.",
                    style = MaterialTheme.typography.bodySmall)
                OutlinedTextField(key, { key = it }, Modifier.fillMaxWidth(), singleLine = true,
                    visualTransformation = PasswordVisualTransformation(), label = { Text("Google AI Studio API Key") },
                    placeholder = { Text("AIza…") })
                if (status.isNotBlank()) Text(status, style = MaterialTheme.typography.bodySmall)
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                    TextButton(enabled = !busy, onClick = onDismiss) { Text("Tutup") }
                    Button(enabled = !busy && key.trim().length >= 20, onClick = {
                        scope.launch {
                            busy = true
                            status = "Menguji API key Gemini..."
                            try {
                                val model = withContext(Dispatchers.IO) { verifyGeminiApiKey(key.trim()) }
                                onSave(key.trim(), model) { ok, message ->
                                    busy = false
                                    status = message
                                    if (ok) onDismiss()
                                }
                            } catch (e: Exception) {
                                busy = false
                                status = "Uji Gemini gagal: " + (e.message ?: "error")
                            }
                        }
                    }) { if (busy) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp) else Text("Test & Simpan") }
                }
            }
        }
    }
}

private fun searchFotMobTeams(term: String): List<FotMobTeam> {
    val url = "https://www.fotmob.com/api/data/search/suggest?term=" +
        URLEncoder.encode(term, "UTF-8").replace("+", "%20")
    val c = URL(url).openConnection() as HttpURLConnection
    c.connectTimeout = 12000
    c.readTimeout = 18000
    c.setRequestProperty("User-Agent", "PBS-CleanYourTV-Manager/1.0.12")
    try {
        if (c.responseCode !in 200..299) throw IllegalStateException("FotMob HTTP " + c.responseCode)
        val groups = JSONArray(c.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() })
        val out = ArrayList<FotMobTeam>()
        val seen = HashSet<String>()
        for (g in 0 until groups.length()) {
            val arr = groups.optJSONObject(g)?.optJSONArray("suggestions") ?: continue
            for (i in 0 until arr.length()) {
                val item = arr.optJSONObject(i) ?: continue
                val id = item.optString("id")
                if (item.optString("type") == "team" && id.matches(Regex("\\d+")) && seen.add(id))
                    out.add(FotMobTeam(id, item.optString("name"), item.optString("leagueName")))
            }
        }
        return out
    } finally { c.disconnect() }
}

private fun verifyGeminiApiKey(key: String): String {
    require(key.matches(Regex("[A-Za-z0-9_-]{20,256}"))) { "Format API key tidak valid." }
    val c = URL("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200")
        .openConnection() as HttpURLConnection
    c.connectTimeout = 12000
    c.readTimeout = 18000
    c.setRequestProperty("x-goog-api-key", key)
    c.setRequestProperty("User-Agent", "PBS-CleanYourTV-Manager/1.0.12")
    try {
        val code = c.responseCode
        if (code !in 200..299) {
            val body = (c.errorStream ?: c.inputStream).bufferedReader(Charsets.UTF_8).use { it.readText() }
            throw IllegalStateException(when (code) {
                400, 401, 403 -> "API key Gemini ditolak."
                429 -> "Kuota Gemini sedang habis (HTTP 429)."
                else -> "Gemini HTTP " + code + ": " + body.take(180)
            })
        }
        val models = JSONObject(c.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }).optJSONArray("models")
        var best: String? = null
        var bestVersion = -1.0
        val version = Pattern.compile("gemini-(\\d+(?:\\.\\d+)?)-flash$")
        for (i in 0 until (models?.length() ?: 0)) {
            val item = models!!.optJSONObject(i) ?: continue
            val name = item.optString("name").removePrefix("models/")
            val methods = item.optJSONArray("supportedGenerationMethods") ?: continue
            if (!methods.toString().contains("generateContent")) continue
            val m = version.matcher(name)
            if (m.find()) {
                val v = m.group(1)?.toDoubleOrNull() ?: continue
                if (v > bestVersion) { bestVersion = v; best = name }
            }
        }
        return best ?: "gemini-2.5-flash"
    } finally { c.disconnect() }
}
'''
p = FEATURE / "PbsTvSettingsSheet.kt"
if p.exists(): raise RuntimeError("PbsTvSettingsSheet.kt already exists")
p.write_text(sheet)

# Add rows below the existing wallpaper and Pixabay controls.
p = DESIGN / "LookMorePage.kt"
once(p, '''    onManageApiKey: (() -> Unit)? = null,
) {''',
'''    onManageApiKey: (() -> Unit)? = null,
    onManagePbsTvSettings: (() -> Unit)? = null,
    onManageGeminiApiKey: (() -> Unit)? = null,
) {''', "More options PBS callbacks")
once(p, '''            if (onManageApiKey != null) {
                ListRow(stringResource(R.string.cyt_look_pixabay_key_item),
                    subtitle = stringResource(R.string.cyt_look_pixabay_key_desc), onClick = onManageApiKey)
            }
''',
'''            if (onManageApiKey != null) {
                ListRow(stringResource(R.string.cyt_look_pixabay_key_item),
                    subtitle = stringResource(R.string.cyt_look_pixabay_key_desc), onClick = onManageApiKey)
                ListDivider()
            }
            if (onManagePbsTvSettings != null) {
                ListRow("Widget Bola, Sholat & Adzan",
                    subtitle = "Atur tim favorit, lokasi sholat, pengingat dan suara adzan dari Manager.",
                    onClick = onManagePbsTvSettings)
                ListDivider()
            }
            if (onManageGeminiApiKey != null) {
                ListRow("Gemini API Key",
                    subtitle = "Uji, simpan terenkripsi, dan sinkronkan key Gemini ke TV.",
                    onClick = onManageGeminiApiKey)
            }
''', "Insert PBS TV and Gemini rows")

# Carry callbacks through LookEditorSheet and LookEditor.
p = DESIGN / "LookEditor.kt"
once(p, '''    onManageApiKey: (() -> Unit)? = null,
) {
    val nav = rememberLookEditorNav()
''',
'''    onManageApiKey: (() -> Unit)? = null,
    onManagePbsTvSettings: (() -> Unit)? = null,
    onManageGeminiApiKey: (() -> Unit)? = null,
) {
    val nav = rememberLookEditorNav()
''', "LookEditorSheet PBS callback parameters")
once(p, '''            photoAfter = photoAfter, onWallpaper = onWallpaper, onLiveWallpaper = onLiveWallpaper, onManageApiKey = onManageApiKey)
''',
'''            photoAfter = photoAfter, onWallpaper = onWallpaper, onLiveWallpaper = onLiveWallpaper, onManageApiKey = onManageApiKey,
            onManagePbsTvSettings = onManagePbsTvSettings, onManageGeminiApiKey = onManageGeminiApiKey)
''', "Pass PBS callbacks to LookEditor")
once(p, '''    onManageApiKey: (() -> Unit)? = null,
) {
    val unsent by rememberUpdatedState''',
'''    onManageApiKey: (() -> Unit)? = null,
    onManagePbsTvSettings: (() -> Unit)? = null,
    onManageGeminiApiKey: (() -> Unit)? = null,
) {
    val unsent by rememberUpdatedState''', "LookEditor PBS callback parameters")
once(p, '''                                onManageApiKey = onManageApiKey,
                            )
''',
'''                                onManageApiKey = onManageApiKey,
                                onManagePbsTvSettings = onManagePbsTvSettings,
                                onManageGeminiApiKey = onManageGeminiApiKey,
                            )
''', "Route PBS callbacks to More options")

# HomeScreen accepts the PBS settings callbacks and passes them to LookSheet.
p = FEATURE / "HomeScreen.kt"
once(p, '''    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit = { _, _, _, done -> done(false, "Transfer wallpaper belum tersedia.") },
) {''',
'''    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit = { _, _, _, done -> done(false, "Transfer wallpaper belum tersedia.") },
    pbsTvSettings: PbsTvSettings = PbsTvSettings(),
    geminiApiKeyPresent: Boolean = false,
    onSavePbsTvSettings: (PbsTvSettings, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Sinkronisasi pengaturan TV belum tersedia.") },
    onSaveGeminiApiKey: (String, String, (Boolean, String) -> Unit) -> Unit = { _, _, done -> done(false, "Sinkronisasi Gemini belum tersedia.") },
    onPickAdzan: (Boolean, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Pemilih audio belum tersedia.") },
) {''', "HomeScreen PBS settings parameters")
once(p, '''        state, onIntent, photos, pixabayApiKey, onSavePixabayApiKey, onSyncPixabayApiKey, onApplyWallpaper,
    )
''',
'''        state, onIntent, photos, pixabayApiKey, onSavePixabayApiKey, onSyncPixabayApiKey, onApplyWallpaper,
        pbsTvSettings, geminiApiKeyPresent, onSavePbsTvSettings, onSaveGeminiApiKey, onPickAdzan,
    )
''', "Pass PBS settings into LookSheet")

# LookSheet owns the settings and Gemini dialogs.
p = FEATURE / "LookSheet.kt"
once(p, '''    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit =
        { _, _, _, done -> done(false, "Transfer wallpaper belum tersedia.") },
) {''',
'''    onApplyWallpaper: (ByteArray, String, String, (Boolean, String) -> Unit) -> Unit =
        { _, _, _, done -> done(false, "Transfer wallpaper belum tersedia.") },
    pbsTvSettings: PbsTvSettings = PbsTvSettings(),
    geminiApiKeyPresent: Boolean = false,
    onSavePbsTvSettings: (PbsTvSettings, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Sinkronisasi pengaturan TV belum tersedia.") },
    onSaveGeminiApiKey: (String, String, (Boolean, String) -> Unit) -> Unit = { _, _, done -> done(false, "Sinkronisasi Gemini belum tersedia.") },
    onPickAdzan: (Boolean, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Pemilih audio belum tersedia.") },
) {''', "LookSheet PBS settings parameters")
once(p, '''    var wallpaperStudioTab by remember { mutableStateOf<Int?>(null) }
    var apiKeyEditorOpen by remember { mutableStateOf(false) }
''',
'''    var wallpaperStudioTab by remember { mutableStateOf<Int?>(null) }
    var apiKeyEditorOpen by remember { mutableStateOf(false) }
    var pbsTvSettingsOpen by remember { mutableStateOf(false) }
    var geminiApiKeyOpen by remember { mutableStateOf(false) }
''', "LookSheet PBS dialog states")
once(p, '''        onManageApiKey = { apiKeyEditorOpen = true },
    )
''',
'''        onManageApiKey = { apiKeyEditorOpen = true },
        onManagePbsTvSettings = { pbsTvSettingsOpen = true },
        onManageGeminiApiKey = { geminiApiKeyOpen = true },
    )
''', "LookSheet More options routes")
anchor = '''    if (apiKeyEditorOpen) PixabayKeyDialog(
        pixabayApiKey = pixabayApiKey,
        onSavePixabayApiKey = onSavePixabayApiKey,
        onSyncPixabayApiKey = onSyncPixabayApiKey,
        onDismiss = { apiKeyEditorOpen = false },
    )
'''
once(p, anchor, anchor + '''    if (pbsTvSettingsOpen) PbsTvSettingsSheet(
        current = pbsTvSettings,
        geminiKeyPresent = geminiApiKeyPresent,
        onSave = onSavePbsTvSettings,
        onManageGeminiKey = { geminiApiKeyOpen = true },
        onPickAdzan = onPickAdzan,
        onDismiss = { pbsTvSettingsOpen = false },
    )
    if (geminiApiKeyOpen) GeminiApiKeyDialog(
        keyPresent = geminiApiKeyPresent,
        onSave = onSaveGeminiApiKey,
        onDismiss = { geminiApiKeyOpen = false },
    )
''', "Render PBS settings and Gemini dialogs")

checks = {
    "More options includes football prayer and adzan": "Widget Bola, Sholat & Adzan" in (DESIGN / "LookMorePage.kt").read_text(),
    "More options includes Gemini API Key": 'ListRow("Gemini API Key"' in (DESIGN / "LookMorePage.kt").read_text(),
    "LookEditor routes settings callbacks": "onManagePbsTvSettings = onManagePbsTvSettings" in (DESIGN / "LookEditor.kt").read_text(),
    "Manager team search, prayer location and adzan controls": all(x in sheet for x in ("searchFotMobTeams", "prayerLat", "prayerLon", "prayerOffsets", "adzanMode", "onPickAdzan")),
    "Gemini API key is tested before saving": "verifyGeminiApiKey" in sheet and "Test & Simpan" in sheet,
    "HomeScreen forwards audio and TV settings callbacks": "onPickAdzan," in (FEATURE / "HomeScreen.kt").read_text(),
}
for name, ok in checks.items(): print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()): raise SystemExit(1)
print("PBS CleanYourTV v1.0.12 Manager settings UI patch applied.")
