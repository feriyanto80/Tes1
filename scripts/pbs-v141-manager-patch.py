from pathlib import Path

F = Path("feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher")
APP = Path("app/src/main/kotlin/tv/cleanyour/app")

def edit(path, old, new, label):
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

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

/** Manager-side CCTV credentials. The AES key is non-exportable and device-bound. */
object PbsCctvCredentialsVault {
    private const val PREFS = "pbs_cctv_manager_secure_v1"
    private const val VALUE = "credential_blob"
    private const val ALIAS = "pbs_cctv_manager_aes_v1"
    private const val IV_BYTES = 12

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        if (store.containsAlias(ALIAS)) return store.getKey(ALIAS, null) as SecretKey
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(
                ALIAS,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
            ).setKeySize(256)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true)
                .build()
        )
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
        require(packed.size > IV_BYTES + 16) { "Vault CCTV Manager tidak valid." }
        val iv = packed.copyOfRange(0, IV_BYTES)
        val encrypted = packed.copyOfRange(IV_BYTES, packed.size)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, iv))
        val plain = cipher.doFinal(encrypted)
        return try {
            val json = JSONObject(String(plain, StandardCharsets.UTF_8))
            val username = json.optString("username", "").trim()
            val password = json.optString("password", "")
            require(username.isNotEmpty() && password.isNotEmpty()) { "Kredensial CCTV Manager kosong." }
            username to password
        } finally {
            Arrays.fill(plain, 0)
            Arrays.fill(packed, 0)
        }
    }

    fun readUsername(context: Context): String =
        runCatching { read(context)?.first.orEmpty() }.getOrDefault("")

    fun save(context: Context, username: String, password: String) {
        val user = username.trim()
        require(user.isNotEmpty() && user.length <= 120) { "Username CCTV tidak valid." }
        require(password.isNotEmpty() && password.length <= 256) { "Password CCTV tidak valid." }
        val json = JSONObject().put("username", user).put("password", password)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key())
        val iv = cipher.iv
        val encrypted = cipher.doFinal(json.toString().toByteArray(StandardCharsets.UTF_8))
        val packed = ByteArray(iv.size + encrypted.size)
        System.arraycopy(iv, 0, packed, 0, iv.size)
        System.arraycopy(encrypted, 0, packed, iv.size, encrypted.size)
        val saved = context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putString(VALUE, Base64.encodeToString(packed, Base64.NO_WRAP)).commit()
        Arrays.fill(packed, 0)
        Arrays.fill(encrypted, 0)
        check(saved) { "Gagal menyimpan kredensial CCTV terenkripsi di Manager." }
    }

    fun clear(context: Context) {
        context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().remove(VALUE).commit()
        runCatching {
            val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
            if (store.containsAlias(ALIAS)) store.deleteEntry(ALIAS)
        }
    }
}
'''
vaultPath = F / "PbsCctvCredentialsVault.kt"
if vaultPath.exists():
    raise RuntimeError("PbsCctvCredentialsVault.kt already exists")
vaultPath.write_text(vault)

p = F / "PbsCameraDiscovery.kt"
edit(p, "import androidx.compose.ui.Modifier\n",
     "import androidx.compose.ui.Modifier\nimport androidx.compose.ui.platform.LocalContext\n",
     "LocalContext import")
edit(p, "internal fun PbsCameraDiscovery(selectedId: String, onSelect: (String)->Unit) {\n    var username by remember { mutableStateOf(\"\") }",
     "internal fun PbsCameraDiscovery(selectedId: String, onSelect: (String)->Unit) {\n    val context = LocalContext.current.applicationContext\n    var username by remember(context) { mutableStateOf(PbsCctvCredentialsVault.readUsername(context)) }",
     "Manager CCTV context and saved username")
edit(p, "    var message by remember { mutableStateOf(\"Belum login Manager\") }\n    val scope=rememberCoroutineScope()\n",
     """    var message by remember { mutableStateOf("Belum login Manager") }
    var credentialSaved by remember(context) { mutableStateOf(PbsCctvCredentialsVault.hasCredentials(context)) }
    val scope=rememberCoroutineScope()

    LaunchedEffect(context) {
        val saved = runCatching { PbsCctvCredentialsVault.read(context) }.getOrNull()
        if (saved != null && session == null) {
            username = saved.first
            busy = true
            try {
                val reply = withContext(Dispatchers.IO) {
                    cctvCall("/api/login", JSONObject().put("username", saved.first).put("password", saved.second))
                }
                val csrf = reply.data.optString("csrf")
                if (reply.cookie.isEmpty() || !cameraHex.matches(csrf)) throw CctvFailure("SESSION_TIDAK_VALID")
                val restored = ViewerSession(reply.cookie, csrf)
                session = restored
                cameras = withContext(Dispatchers.IO) { registry(restored) }
                message = "Login Manager dipulihkan • kamera aktif: " + cameras.size
            } catch (e: Exception) {
                cameras = emptyList()
                session = null
                message = "PEMULIHAN LOGIN: " + diagnostic(e)
            } finally {
                busy = false
            }
        }
    }
""", "Manager credential restore")
edit(p, "                    val s=ViewerSession(reply.cookie,csrf)\n                    session=s",
     "                    PbsCctvCredentialsVault.save(context,u,p)\n                    credentialSaved=true\n                    val s=ViewerSession(reply.cookie,csrf)\n                    session=s",
     "persist validated Manager credentials")
edit(p, "    Text(message,style=MaterialTheme.typography.bodySmall)\n",
     """    Text(message,style=MaterialTheme.typography.bodySmall)
    if (credentialSaved) {
        Text("Kredensial viewer tersimpan terenkripsi di Manager.", style=MaterialTheme.typography.bodySmall)
        TextButton(onClick = {
            PbsCctvCredentialsVault.clear(context)
            credentialSaved = false
            username = ""
            password = ""
            message = "Kredensial tersimpan di Manager telah dihapus."
        }, enabled = !busy) { Text("Hapus kredensial tersimpan") }
    }
""", "credential vault status and clear action")
edit(p, "    Text(\"Tidak ada kode pairing. Login viewer dilakukan satu kali langsung di TV; kredensial dan sesi disimpan terenkripsi oleh Android Keystore, lalu dipulihkan otomatis saat TV dibuka kembali.\",style=MaterialTheme.typography.bodySmall)",
     "    Text(\"Login Manager menyimpan user/password dalam Android Keystore AES-GCM. Tekan Sinkronisasi untuk mengirim melalui koneksi ADB tepercaya; TV mengenkripsi ulang di Android Keystore. Tidak ada kode pairing.\",style=MaterialTheme.typography.bodySmall)",
     "explain secure Manager-to-TV sync")

p = APP / "AppRoot.kt"
edit(p, "import tv.cleanyour.feature.launcher.HomeScreen\n",
     "import tv.cleanyour.feature.launcher.PbsCctvCredentialsVault\nimport tv.cleanyour.feature.launcher.HomeScreen\n",
     "credential vault import")
edit(p, """                                    syncPbsTvSettings(graph, TvId(key.tvId), value,
                                        GeminiKeyVault.read(context), GeminiKeyVault.readModel(context))""",
     """                                    syncPbsTvSettings(graph, TvId(key.tvId), value,
                                        GeminiKeyVault.read(context), GeminiKeyVault.readModel(context),
                                        PbsCctvCredentialsVault.read(context))""",
     "include CCTV credentials in settings sync")
edit(p, "                                    syncPbsTvSettings(graph, TvId(key.tvId), updated, value, model)",
     "                                    syncPbsTvSettings(graph, TvId(key.tvId), updated, value, model, PbsCctvCredentialsVault.read(context))",
     "include CCTV credentials in Gemini-triggered sync")
edit(p, '"Pengaturan berhasil disinkronkan dan diverifikasi di TV: widget sholat, kalender, bola, cuaca dan Resource Center."',
     '"Pengaturan TV berhasil disinkronkan dan diverifikasi. Kredensial CCTV ikut dikirim jika sudah tersimpan di Manager."',
     "sync success status")
edit(p, """    geminiKey: String,
    geminiModel: String,
) {""",
     """    geminiKey: String,
    geminiModel: String,
    cctvCredentials: Pair<String, String>?,
) {""",
     "sync function credential parameter")
edit(p, """    if (geminiKey.isNotBlank()) json.put("gemini_key", geminiKey)
    if (geminiModel.isNotBlank()) json.put("gemini_model", geminiModel)
""",
     """    if (geminiKey.isNotBlank()) json.put("gemini_key", geminiKey)
    if (geminiModel.isNotBlank()) json.put("gemini_model", geminiModel)
    if (cctvCredentials != null) {
        val (cctvUsername, cctvPassword) = cctvCredentials
        require(cctvUsername.isNotBlank() && cctvUsername.length <= 120) { "Username CCTV tidak valid." }
        require(cctvPassword.isNotEmpty() && cctvPassword.length <= 256) { "Password CCTV tidak valid." }
        json.put("cctv_username", cctvUsername)
        json.put("cctv_password", cctvPassword)
    }
""",
     "include credentials in authenticated TV sync payload")

p = Path("app/build.gradle.kts")
s = p.read_text()
if s.count("versionCode = 70") != 1 or s.count('versionName = "1.0.40"') != 1:
    raise RuntimeError("Manager v1.0.41 version anchor mismatch")
p.write_text(s.replace("versionCode = 70", "versionCode = 71", 1)
              .replace('versionName = "1.0.40"', 'versionName = "1.0.41"', 1))

discovery = (F / "PbsCameraDiscovery.kt").read_text()
appRoot = (APP / "AppRoot.kt").read_text()
checks = {
    "Manager credentials use AndroidKeyStore AES-GCM": "AndroidKeyStore" in vault and "AES/GCM/NoPadding" in vault,
    "Manager credentials are persisted after validated login": "PbsCctvCredentialsVault.save(context,u,p)" in discovery,
    "Manager can restore saved viewer credentials": "LaunchedEffect(context)" in discovery and "PbsCctvCredentialsVault.read(context)" in discovery,
    "Manager-to-TV sync carries credentials": '"cctv_username"' in appRoot and '"cctv_password"' in appRoot,
    "No pairing code is introduced": "pairingCode" not in discovery,
    "Manager v1.0.41": "versionCode = 71" in (Path("app/build.gradle.kts")).read_text() and 'versionName = "1.0.41"' in (Path("app/build.gradle.kts")).read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS v1.0.41 Manager CCTV credential bridge checks failed")
print("PBS CleanYourTV v1.0.41 Manager credential bridge applied.")
