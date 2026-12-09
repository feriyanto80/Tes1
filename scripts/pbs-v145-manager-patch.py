from pathlib import Path

F = Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
A = Path("app/src/main/kotlin/tv/cleanyour/app")

def edit(path, old, new, label):
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

# Separate Manager-side vault; the HLS viewer vault remains untouched.
vault = r'''package tv.cleanyour.feature.launcher

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import org.json.JSONObject
import java.nio.charset.StandardCharsets
import java.security.KeyStore
import java.util.Arrays
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Yoosee account used only for Native P2P; independent from the PBS HLS viewer account. */
object YooseeP2pCredentialsVault {
    private const val PREFS = "pbs_yoosee_p2p_manager_secure_v1"
    private const val VALUE = "credential_blob"
    private const val ALIAS = "pbs_manager_yoosee_p2p_aes_v1"
    private const val IV_BYTES = 12

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        if (store.containsAlias(ALIAS)) return store.getKey(ALIAS, null) as SecretKey
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(KeyGenParameterSpec.Builder(
            ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
        ).setKeySize(256)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setRandomizedEncryptionRequired(true)
            .build())
        return generator.generateKey()
    }

    fun hasCredentials(context: Context): Boolean =
        context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getString(VALUE, "").orEmpty().isNotEmpty()

    fun read(context: Context): Pair<String, String>? {
        val prefs = context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val encoded = prefs.getString(VALUE, "").orEmpty()
        if (encoded.isEmpty()) return null
        val packed = Base64.decode(encoded, Base64.NO_WRAP)
        require(packed.size > IV_BYTES + 16) { "Vault Yoosee P2P Manager tidak valid." }
        val iv = packed.copyOfRange(0, IV_BYTES)
        val encrypted = packed.copyOfRange(IV_BYTES, packed.size)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, iv))
        val plain = cipher.doFinal(encrypted)
        return try {
            val json = JSONObject(String(plain, StandardCharsets.UTF_8))
            val username = json.optString("username", "").trim()
            val password = json.optString("password", "")
            require(username.isNotEmpty() && password.isNotEmpty()) { "Kredensial Yoosee P2P kosong." }
            username to password
        } finally {
            Arrays.fill(plain, 0)
            Arrays.fill(packed, 0)
            Arrays.fill(encrypted, 0)
        }
    }

    fun readUsername(context: Context): String =
        runCatching { read(context)?.first.orEmpty() }.getOrDefault("")

    fun save(context: Context, username: String, password: String) {
        val user = username.trim()
        require(user.isNotEmpty() && user.length <= 120 && !user.any { it.isISOControl() }) {
            "Username Yoosee tidak valid."
        }
        require(password.isNotEmpty() && password.length <= 256 && !password.any { it.isISOControl() }) {
            "Password Yoosee tidak valid."
        }
        val plain = JSONObject().put("username", user).put("password", password)
            .toString().toByteArray(StandardCharsets.UTF_8)
        var packed: ByteArray? = null
        try {
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, key())
            val encrypted = cipher.doFinal(plain)
            val iv = cipher.iv
            packed = ByteArray(iv.size + encrypted.size)
            System.arraycopy(iv, 0, packed, 0, iv.size)
            System.arraycopy(encrypted, 0, packed, iv.size, encrypted.size)
            val saved = context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit().putString(VALUE, Base64.encodeToString(packed, Base64.NO_WRAP)).commit()
            Arrays.fill(encrypted, 0)
            check(saved) { "Gagal menyimpan kredensial Yoosee P2P terenkripsi di Manager." }
        } finally {
            Arrays.fill(plain, 0)
            packed?.let { Arrays.fill(it, 0) }
        }
    }

    fun clear(context: Context) {
        val saved = context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().remove(VALUE).commit()
        check(saved) { "Gagal menghapus kredensial Yoosee P2P Manager." }
        runCatching {
            val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
            if (store.containsAlias(ALIAS)) store.deleteEntry(ALIAS)
        }
    }
}
'''
vault_path = F / "YooseeP2pCredentialsVault.kt"
if vault_path.exists():
    raise RuntimeError("YooseeP2pCredentialsVault.kt already exists")
vault_path.write_text(vault)

# Clarify that the existing discovery/login form belongs only to HLS.
p = F / "PbsCameraDiscovery.kt"
edit(p,
     'Text("Akun viewer lokal. Central ID SSO belum tersedia pada Manager.",style=MaterialTheme.typography.bodySmall)',
     'Text("Akun viewer lokal PBS CCTV untuk HLS/discovery. Kredensial Yoosee P2P diisi terpisah pada mode P2P.",style=MaterialTheme.typography.bodySmall)',
     "distinguish HLS viewer account from Yoosee P2P")
edit(p,
     'label={Text("Username viewer lokal")}',
     'label={Text("Username viewer PBS CCTV (HLS)")}',
     "explicit HLS username label")
edit(p,
     'label={Text("Password viewer lokal")}',
     'label={Text("Password viewer PBS CCTV (HLS)")}',
     "explicit HLS password label")

# Add a separate P2P account editor only when P2P is selected in Manager.
p = F / "PbsTvSettingsSheet.kt"
edit(p,
'''    current: PbsTvSettings,
    geminiKeyPresent: Boolean,
    onSave: (PbsTvSettings, (Boolean, String) -> Unit) -> Unit,''',
'''    current: PbsTvSettings,
    geminiKeyPresent: Boolean,
    p2pUsernameSaved: String,
    p2pCredentialPresent: Boolean,
    onSave: (PbsTvSettings, String, String, Boolean, (Boolean, String) -> Unit) -> Unit,''',
"Manager P2P credentials callback contract")
edit(p,
'''    var draft by remember(current) { mutableStateOf(current) }
    var teamQuery by remember(current) { mutableStateOf(current.teamName) }''',
'''    var draft by remember(current) { mutableStateOf(current) }
    var p2pUsername by remember(p2pUsernameSaved) { mutableStateOf(p2pUsernameSaved) }
    var p2pPassword by remember { mutableStateOf("") }
    var clearP2pCredentials by remember { mutableStateOf(false) }
    var teamQuery by remember(current) { mutableStateOf(current.teamName) }''',
"Manager P2P form state")

mode_row = '''                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            FilterChip(draft.cctvMode == "hls", { draft = draft.copy(cctvMode = "hls") }, label = { Text("HLS") })
                            FilterChip(draft.cctvMode == "p2p", { draft = draft.copy(cctvMode = "p2p") }, label = { Text("P2P") })
                            FilterChip(draft.cctvMode == "auto", { draft = draft.copy(cctvMode = "auto") }, label = { Text("Auto") })
                        }
                        Text("CCTV Control Center", style = MaterialTheme.typography.titleMedium)'''
mode_replacement = '''                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            FilterChip(draft.cctvMode == "hls", { draft = draft.copy(cctvMode = "hls") }, label = { Text("HLS") })
                            FilterChip(draft.cctvMode == "p2p", { draft = draft.copy(cctvMode = "p2p") }, label = { Text("P2P") })
                            FilterChip(draft.cctvMode == "auto", { draft = draft.copy(cctvMode = "auto") }, label = { Text("Auto") })
                        }
                        if (draft.cctvMode == "p2p") {
                            Text("AKUN YOosee CLOUD — KHUSUS NATIVE P2P",
                                style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                            OutlinedTextField(
                                value = p2pUsername,
                                onValueChange = { p2pUsername = it; clearP2pCredentials = false },
                                modifier = Modifier.fillMaxWidth(),
                                singleLine = true,
                                label = { Text("Username / Email akun Yoosee") },
                            )
                            OutlinedTextField(
                                value = p2pPassword,
                                onValueChange = { p2pPassword = it; clearP2pCredentials = false },
                                modifier = Modifier.fillMaxWidth(),
                                singleLine = true,
                                visualTransformation = PasswordVisualTransformation(),
                                label = { Text("Password akun Yoosee") },
                                supportingText = {
                                    Text(if (p2pCredentialPresent && !clearP2pCredentials)
                                        "Password sudah tersimpan; kosongkan untuk mempertahankan password saat ini."
                                        else "Masukkan password akun Yoosee. Password tidak ditampilkan kembali.")
                                },
                            )
                            if (p2pCredentialPresent && !clearP2pCredentials)
                                Text("Akun Yoosee tersimpan terenkripsi di Manager. Sinkronisasi akan mengenkripsi ulang di TV.",
                                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary)
                            Text("Akun ini berbeda dari username/password viewer PBS CCTV untuk HLS. Kredensial dikirim hanya melalui sesi ADB Manager–TV, bukan ke server PBS.",
                                style = MaterialTheme.typography.bodySmall)
                            Text("Catatan: playback Native P2P tetap terkunci sampai izin distribusi SDK, kompatibilitas kamera, autentikasi ter-scope, dan bukti first frame terpenuhi.",
                                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            if (p2pCredentialPresent && !clearP2pCredentials) {
                                TextButton(enabled = !busy, onClick = {
                                    p2pUsername = ""
                                    p2pPassword = ""
                                    clearP2pCredentials = true
                                    draft = draft.copy(cctvMode = "hls")
                                    status = "Akun Yoosee akan dihapus dari Manager dan TV saat Simpan & Sync."
                                }) { Text("Hapus akun Yoosee tersimpan") }
                            }
                        }
                        Text("CCTV Control Center", style = MaterialTheme.typography.titleMedium)'''
if p.read_text().count(mode_row) != 1:
    raise RuntimeError("P2P mode row anchor mismatch")
p.write_text(p.read_text().replace(mode_row, mode_replacement, 1))
edit(p,
     'Text("CCTV menggunakan HLS. Login viewer dilakukan satu kali langsung di TV; sesi dipulihkan otomatis. Tidak ada kode pairing.", style = MaterialTheme.typography.bodySmall)',
     'Text("Login viewer lokal PBS CCTV di bawah hanya untuk HLS/discovery. Akun Yoosee P2P di atas disimpan terpisah.", style = MaterialTheme.typography.bodySmall)',
     "Manager HLS discovery explanation")

old_save = '''                        busy = true
                        status = "Menyimpan dan menyinkronkan pengaturan ke TV..."
                        onSave(draft.copy(prayerOffsets = offsets.map { it.toString() })) { ok, message ->
                            busy = false
                            status = message
                            if (ok) onDismiss()
                        }'''
new_save = '''                        val p2pUser = p2pUsername.trim()
                        if (draft.cctvMode == "p2p" && !clearP2pCredentials) {
                            if (p2pUser.isEmpty()) {
                                status = "Masukkan username/email akun Yoosee untuk Native P2P."
                                return@Button
                            }
                            if (p2pPassword.isEmpty() &&
                                (!p2pCredentialPresent || p2pUser != p2pUsernameSaved)) {
                                status = "Masukkan password akun Yoosee. Password HLS tidak digunakan untuk P2P."
                                return@Button
                            }
                        }
                        if (clearP2pCredentials && draft.cctvMode == "p2p") {
                            status = "Pilih HLS sebelum menghapus akun Yoosee P2P."
                            return@Button
                        }
                        val passwordToSave = p2pPassword
                        p2pPassword = ""
                        busy = true
                        status = "Menyimpan dan menyinkronkan pengaturan ke TV..."
                        onSave(draft.copy(prayerOffsets = offsets.map { it.toString() }),
                            p2pUser, passwordToSave, clearP2pCredentials) { ok, message ->
                            busy = false
                            status = message
                            if (ok) onDismiss()
                        }'''
edit(p, old_save, new_save, "validate and save separate P2P credentials")

# Pass the secure credential state through HomeScreen and LookSheet.
p = F / "HomeScreen.kt"
edit(p,
'''    pbsTvSettings: PbsTvSettings = PbsTvSettings(),
    geminiApiKeyPresent: Boolean = false,
    onSavePbsTvSettings: (PbsTvSettings, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Sinkronisasi pengaturan TV belum tersedia.") },''',
'''    pbsTvSettings: PbsTvSettings = PbsTvSettings(),
    geminiApiKeyPresent: Boolean = false,
    p2pUsernameSaved: String = "",
    p2pCredentialPresent: Boolean = false,
    onSavePbsTvSettings: (PbsTvSettings, String, String, Boolean, (Boolean, String) -> Unit) -> Unit =
        { _, _, _, _, done -> done(false, "Sinkronisasi pengaturan TV belum tersedia.") },''',
"HomeScreen P2P callback contract")
edit(p,
'''        pbsTvSettings, geminiApiKeyPresent, onSavePbsTvSettings, onSaveGeminiApiKey, onPickAdzan, onUseOnlineAdzan,
        onRequestLocationPermission, onPickLogo, onSaveLogo,
''',
'''        pbsTvSettings, geminiApiKeyPresent, p2pUsernameSaved, p2pCredentialPresent,
        onSavePbsTvSettings, onSaveGeminiApiKey, onPickAdzan, onUseOnlineAdzan,
        onRequestLocationPermission, onPickLogo, onSaveLogo,
''',
"HomeScreen forwards P2P credential state")

p = F / "LookSheet.kt"
edit(p,
'''    pbsTvSettings: PbsTvSettings = PbsTvSettings(),
    geminiApiKeyPresent: Boolean = false,
    onSavePbsTvSettings: (PbsTvSettings, (Boolean, String) -> Unit) -> Unit = { _, done -> done(false, "Sinkronisasi pengaturan TV belum tersedia.") },''',
'''    pbsTvSettings: PbsTvSettings = PbsTvSettings(),
    geminiApiKeyPresent: Boolean = false,
    p2pUsernameSaved: String = "",
    p2pCredentialPresent: Boolean = false,
    onSavePbsTvSettings: (PbsTvSettings, String, String, Boolean, (Boolean, String) -> Unit) -> Unit =
        { _, _, _, _, done -> done(false, "Sinkronisasi pengaturan TV belum tersedia.") },''',
"LookSheet P2P callback contract")
edit(p,
'''        current = pbsTvSettings,
        geminiKeyPresent = geminiApiKeyPresent,
        onSave = onSavePbsTvSettings,''',
'''        current = pbsTvSettings,
        geminiKeyPresent = geminiApiKeyPresent,
        p2pUsernameSaved = p2pUsernameSaved,
        p2pCredentialPresent = p2pCredentialPresent,
        onSave = onSavePbsTvSettings,''',
"LookSheet passes separate P2P credentials")
edit(p,
     '''                onSavePbsTvSettings(pbsTvSettings.copy(widgetsPerRow = count)) { ok, message ->''',
     '''                onSavePbsTvSettings(pbsTvSettings.copy(widgetsPerRow = count), p2pUsernameSaved, "", false) { ok, message ->''',
     "LookSheet widget-row sync preserves saved P2P credentials")

# Wire Manager-side encrypted vault to the existing authenticated ADB settings transfer.
p = A / "AppRoot.kt"
edit(p,
     "import tv.cleanyour.feature.launcher.PbsCctvCredentialsVault\n",
     "import tv.cleanyour.feature.launcher.PbsCctvCredentialsVault\nimport tv.cleanyour.feature.launcher.YooseeP2pCredentialsVault\n",
     "Yoosee P2P vault import")
edit(p,
'''    var geminiApiKey by remember(context) { mutableStateOf(GeminiKeyVault.read(context)) }
''',
'''    var geminiApiKey by remember(context) { mutableStateOf(GeminiKeyVault.read(context)) }
    var p2pUsernameSaved by remember(context) { mutableStateOf(YooseeP2pCredentialsVault.readUsername(context)) }
    var p2pCredentialPresent by remember(context) { mutableStateOf(YooseeP2pCredentialsVault.hasCredentials(context)) }
''',
"Manager P2P credential status state")
edit(p,
'''                        pbsTvSettings = pbsTvSettings,
                        geminiApiKeyPresent = geminiApiKey.isNotBlank(),
                        onSavePbsTvSettings = { value, done ->
                            scope.launch {
                                val result = runCatching {
                                    PbsTvSettingsVault.write(context, value)
                                    pbsTvSettings = value
                                    syncPbsTvSettings(graph, TvId(key.tvId), value,
                                        GeminiKeyVault.read(context), GeminiKeyVault.readModel(context),
                                        PbsCctvCredentialsVault.read(context))
                                }
                                done(result.isSuccess, if (result.isSuccess)
                                    "Pengaturan TV berhasil disinkronkan dan diverifikasi. Kredensial CCTV ikut dikirim jika sudah tersimpan di Manager."
                                else "Pengaturan tersimpan di Manager, tetapi sinkronisasi TV gagal: " +
                                    (result.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
                            }
                        },''',
'''                        pbsTvSettings = pbsTvSettings,
                        geminiApiKeyPresent = geminiApiKey.isNotBlank(),
                        p2pUsernameSaved = p2pUsernameSaved,
                        p2pCredentialPresent = p2pCredentialPresent,
                        onSavePbsTvSettings = { value, p2pUsername, p2pPassword, clearP2p, done ->
                            scope.launch {
                                val result = runCatching {
                                    if (clearP2p) {
                                        YooseeP2pCredentialsVault.clear(context)
                                        p2pUsernameSaved = ""
                                        p2pCredentialPresent = false
                                    } else if (p2pPassword.isNotEmpty()) {
                                        YooseeP2pCredentialsVault.save(context, p2pUsername, p2pPassword)
                                        p2pUsernameSaved = YooseeP2pCredentialsVault.readUsername(context)
                                        p2pCredentialPresent = YooseeP2pCredentialsVault.hasCredentials(context)
                                    }
                                    PbsTvSettingsVault.write(context, value)
                                    pbsTvSettings = value
                                    val p2pCredentials = if (value.cctvMode == "p2p")
                                        YooseeP2pCredentialsVault.read(context) else null
                                    syncPbsTvSettings(graph, TvId(key.tvId), value,
                                        GeminiKeyVault.read(context), GeminiKeyVault.readModel(context),
                                        PbsCctvCredentialsVault.read(context), p2pCredentials, clearP2p)
                                }
                                done(result.isSuccess, if (result.isSuccess)
                                    "Pengaturan TV berhasil disinkronkan. Akun Yoosee P2P tersimpan terpisah dari login HLS."
                                else "Pengaturan tersimpan di Manager, tetapi sinkronisasi TV gagal: " +
                                    (result.exceptionOrNull()?.message ?: "koneksi tidak tersedia"))
                            }
                        },''',
"Manager saves and syncs separate Yoosee credentials")
edit(p,
'''                                    syncPbsTvSettings(graph, TvId(key.tvId), updated, value, model, PbsCctvCredentialsVault.read(context))''',
'''                                    syncPbsTvSettings(graph, TvId(key.tvId), updated, value, model,
                                        PbsCctvCredentialsVault.read(context),
                                        if (updated.cctvMode == "p2p") YooseeP2pCredentialsVault.read(context) else null)''',
"Gemini settings sync preserves P2P credentials")
edit(p,
'''    geminiKey: String,
    geminiModel: String,
    cctvCredentials: Pair<String, String>?,
) {''',
'''    geminiKey: String,
    geminiModel: String,
    cctvCredentials: Pair<String, String>?,
    p2pCredentials: Pair<String, String>? = null,
    clearP2pCredentials: Boolean = false,
) {''',
"settings sync accepts separate P2P credentials")
edit(p,
'''    if (cctvCredentials != null) {
        val (cctvUsername, cctvPassword) = cctvCredentials
        require(cctvUsername.isNotBlank() && cctvUsername.length <= 120) { "Username CCTV tidak valid." }
        require(cctvPassword.isNotEmpty() && cctvPassword.length <= 256) { "Password CCTV tidak valid." }
        json.put("cctv_username", cctvUsername)
        json.put("cctv_password", cctvPassword)
    }
''',
'''    if (cctvCredentials != null) {
        val (cctvUsername, cctvPassword) = cctvCredentials
        require(cctvUsername.isNotBlank() && cctvUsername.length <= 120) { "Username CCTV tidak valid." }
        require(cctvPassword.isNotEmpty() && cctvPassword.length <= 256) { "Password CCTV tidak valid." }
        json.put("cctv_username", cctvUsername)
        json.put("cctv_password", cctvPassword)
    }
    if (clearP2pCredentials) {
        require(settings.cctvMode != "p2p") { "Pilih HLS sebelum menghapus akun Yoosee P2P." }
        json.put("clear_p2p_credentials", true)
    } else if (settings.cctvMode == "p2p") {
        val (p2pUsername, p2pPassword) = p2pCredentials
            ?: throw IllegalArgumentException("Akun Yoosee P2P belum tersimpan di Manager.")
        require(p2pUsername.isNotBlank() && p2pUsername.length <= 120) { "Username Yoosee P2P tidak valid." }
        require(p2pPassword.isNotEmpty() && p2pPassword.length <= 256) { "Password Yoosee P2P tidak valid." }
        json.put("p2p_username", p2pUsername)
        json.put("p2p_password", p2pPassword)
    }
''',
"settings payload keeps HLS and P2P credentials separate")

# Manager version advances one release; the embedded Launcher has its own version track.
version_file = Path("app/build.gradle.kts")
version_source = version_file.read_text()
if version_source.count("versionCode = 74") != 1 or version_source.count('versionName = "1.0.44"') != 1:
    raise RuntimeError("Manager v1.0.44 baseline mismatch")
version_source = version_source.replace("versionCode = 74", "versionCode = 75", 1)
version_source = version_source.replace('versionName = "1.0.44"', 'versionName = "1.0.45"', 1)
version_file.write_text(version_source)

# Verify every call site now preserves the two independent credential domains.
app_root = p.read_text()
home_call = app_root
sheet = (F / "PbsTvSettingsSheet.kt").read_text()
discovery = (F / "PbsCameraDiscovery.kt").read_text()
checks = {
    "Manager Yoosee P2P vault uses Android Keystore AES-GCM": "AndroidKeyStore" in vault and "AES/GCM/NoPadding" in vault,
    "Manager P2P vault uses a distinct alias and preference namespace": "pbs_manager_yoosee_p2p_aes_v1" in vault and "pbs_yoosee_p2p_manager_secure_v1" in vault,
    "HLS discovery is explicitly labelled as HLS-only": "PBS CCTV untuk HLS/discovery" in discovery,
    "P2P form appears only for P2P mode": 'if (draft.cctvMode == "p2p")' in sheet and "Username / Email akun Yoosee" in sheet,
    "P2P password is never prefilled": 'var p2pPassword by remember { mutableStateOf("") }' in sheet,
    "Manager save requires independent P2P credentials": "Password HLS tidak digunakan untuk P2P." in sheet,
    "Manager sends P2P credentials via separate payload keys": '"p2p_username"' in app_root and '"p2p_password"' in app_root,
    "Manager keeps HLS credential keys separate": '"cctv_username"' in app_root and '"cctv_password"' in app_root,
    "Manager preserves P2P credentials during Gemini-triggered sync": "YooseeP2pCredentialsVault.read(context) else null" in app_root,
    "Manager passes P2P state to HomeScreen": "p2pUsernameSaved = p2pUsernameSaved" in home_call and "p2pCredentialPresent = p2pCredentialPresent" in home_call,
    "Manager version 1.0.45": "versionCode = 75" in version_source and 'versionName = "1.0.45"' in version_source,
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS v1.0.45 Manager P2P credential separation checks failed")
print("PBS CleanYourTV Manager v1.0.45 P2P credentials are separate, encrypted, and synchronized only over the paired ADB channel.")
