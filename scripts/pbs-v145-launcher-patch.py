from pathlib import Path

J = Path("launcher/app/src/main/java/com/gathin/tvhome")

def edit(path, old, new, label):
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

# Independent Android Keystore vault. It is deliberately separate from
# PbsCctvVault, which owns only PBS HLS viewer credentials and cookies.
vault = r'''package com.gathin.tvhome;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import org.json.JSONObject;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** Separate Yoosee P2P account vault; never shares the PBS HLS viewer key or preferences. */
final class PbsYooseeP2pVault {
    private static final String PREFS = "pbs_yoosee_p2p_secure_v1";
    private static final String VALUE = "credential_blob";
    private static final String ALIAS = "pbs_yoosee_p2p_aes_v1";
    private static final int IV_BYTES = 12;
    private PbsYooseeP2pVault() {}

    private static SecretKey key() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if (store.containsAlias(ALIAS)) return (SecretKey) store.getKey(ALIAS, null);
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setKeySize(256)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true).build());
        return generator.generateKey();
    }

    static boolean hasCredentials(Context context) {
        return !context.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(VALUE, "").isEmpty();
    }

    static JSONObject read(Context context) throws Exception {
        String encoded = context.getApplicationContext()
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(VALUE, "");
        if (encoded.isEmpty()) return new JSONObject();
        byte[] packed = Base64.decode(encoded, Base64.NO_WRAP);
        try {
            if (packed.length <= IV_BYTES + 16) throw new IllegalStateException("Yoosee P2P vault invalid");
            byte[] iv = Arrays.copyOfRange(packed, 0, IV_BYTES);
            byte[] encrypted = Arrays.copyOfRange(packed, IV_BYTES, packed.length);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, iv));
            byte[] plain = cipher.doFinal(encrypted);
            try {
                return new JSONObject(new String(plain, StandardCharsets.UTF_8));
            } finally {
                Arrays.fill(plain, (byte) 0);
                Arrays.fill(encrypted, (byte) 0);
            }
        } finally {
            Arrays.fill(packed, (byte) 0);
        }
    }

    static void save(Context context, String username, String password) throws Exception {
        String user = username == null ? "" : username.trim();
        if (user.isEmpty() || user.length() > 120 || user.matches(".*[\\x00-\\x1f\\x7f].*")
                || password == null || password.isEmpty() || password.length() > 256
                || password.matches(".*[\\x00-\\x1f\\x7f].*"))
            throw new IllegalArgumentException("Yoosee P2P credentials invalid");
        byte[] plain = new JSONObject().put("username", user).put("password", password)
                .toString().getBytes(StandardCharsets.UTF_8);
        byte[] packed = null;
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, key());
            byte[] encrypted = cipher.doFinal(plain);
            packed = new byte[cipher.getIV().length + encrypted.length];
            System.arraycopy(cipher.getIV(), 0, packed, 0, cipher.getIV().length);
            System.arraycopy(encrypted, 0, packed, cipher.getIV().length, encrypted.length);
            boolean saved = context.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putString(VALUE, Base64.encodeToString(packed, Base64.NO_WRAP)).commit();
            Arrays.fill(encrypted, (byte) 0);
            if (!saved) throw new IllegalStateException("Yoosee P2P vault persistence failed");
        } finally {
            Arrays.fill(plain, (byte) 0);
            if (packed != null) Arrays.fill(packed, (byte) 0);
        }
    }

    static void clear(Context context) throws Exception {
        if (!context.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit().remove(VALUE).commit())
            throw new IllegalStateException("Yoosee P2P credential removal failed");
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if (store.containsAlias(ALIAS)) store.deleteEntry(ALIAS);
    }
}
'''
vault_path = J / "PbsYooseeP2pVault.java"
if vault_path.exists():
    raise RuntimeError("PbsYooseeP2pVault.java already exists")
vault_path.write_text(vault)

# Extend the existing one-shot Manager settings receiver. The payload is
# already deleted immediately after read by the v141 hardening patch.
p = J / "PbsManagerSettings.java"
s = p.read_text()
anchor = '''        SharedPreferences.Editor e = p.edit();
        boolean footballChanged = false;'''
replacement = '''        String p2pUsername = null;
        String p2pPassword = null;
        boolean clearP2pCredentials = j.optBoolean("clear_p2p_credentials", false);
        if (j.has("p2p_username") || j.has("p2p_password")) {
            if (!j.has("p2p_username") || !j.has("p2p_password") || clearP2pCredentials)
                throw new IllegalArgumentException("Kredensial Yoosee P2P tidak lengkap.");
            p2pUsername = j.optString("p2p_username", "").trim();
            p2pPassword = j.optString("p2p_password", "");
            if (p2pUsername.isEmpty() || p2pUsername.length() > 120
                    || p2pPassword.isEmpty() || p2pPassword.length() > 256
                    || p2pUsername.matches(".*[\\\\x00-\\\\x1f\\\\x7f].*")
                    || p2pPassword.matches(".*[\\\\x00-\\\\x1f\\\\x7f].*"))
                throw new IllegalArgumentException("Kredensial Yoosee P2P tidak valid.");
        }

        SharedPreferences.Editor e = p.edit();
        boolean footballChanged = false;'''
if s.count(anchor) != 1:
    raise RuntimeError("Manager receiver credential validation anchor mismatch")
s = s.replace(anchor, replacement, 1)

anchor = '''        if (cctvUsername != null) {
            PbsCctvVault.saveCredentials(context, cctvUsername, cctvPassword);
            PbsCctv.credentialsUpdated();
        }'''
replacement = anchor + '''
        if (clearP2pCredentials) {
            PbsYooseeP2pVault.clear(context);
        } else if (p2pUsername != null) {
            PbsYooseeP2pVault.save(context, p2pUsername, p2pPassword);
        }'''
if s.count(anchor) != 1:
    raise RuntimeError("Manager receiver HLS credential commit anchor mismatch")
s = s.replace(anchor, replacement, 1)
p.write_text(s)

# Label the two authentication systems distinctly and keep native playback
# fail-closed until distribution authorization and first-frame proof exist.
p = J / "PbsCctv.java"
s = p.read_text()
edit(p,
     '"Login akun viewer lokal PBS CCTV"',
     '"Login akun viewer PBS CCTV (HLS)"',
     "explicit HLS login label")
edit(p,
     '"Native P2P (gate: izin SDK dan kompatibilitas kamera belum terverifikasi)"',
     '"Yoosee Native P2P (akun terpisah; aktivasi menunggu SDK resmi)"',
     "separate Yoosee P2P mode label")
edit(p,
     'String[] options={"Login akun viewer PBS CCTV (HLS)","Pilih kamera dari PBS CCTV","Metode koneksi","Kualitas SD / HD","Auto preview: "+(p.getBoolean(AUTO,false)?"ON":"OFF"),"Auto reconnect: "+(p.getBoolean(RETRY,true)?"ON":"OFF"),"Logout sesi CCTV"};',
     'String p2pAccount = PbsYooseeP2pVault.hasCredentials(a.getApplicationContext()) ? "Akun Yoosee P2P: tersimpan" : "Akun Yoosee P2P: belum diatur";\n        String[] options={"Login akun viewer PBS CCTV (HLS)","Pilih kamera dari PBS CCTV","Metode koneksi","Kualitas SD / HD","Auto preview: "+(p.getBoolean(AUTO,false)?"ON":"OFF"),"Auto reconnect: "+(p.getBoolean(RETRY,true)?"ON":"OFF"),"Logout sesi CCTV",p2pAccount};',
     "separate P2P credential status menu")
anchor = 'if(i==6){Session old=session;session=null;cameras=new JSONArray();PbsCctvVault.clear(a.getApplicationContext());authRetryAt=0;changed.run();if(old!=null)IO.execute(()->{try{request("/api/logout",new JSONObject(),old);}catch(Exception ignored){}});}'
replacement = anchor + '\n            if(i==7){error(a,PbsYooseeP2pVault.hasCredentials(a.getApplicationContext()) ? "Akun Yoosee P2P tersimpan terpisah dari akun viewer HLS. Native playback masih menunggu SDK resmi dan uji first-frame." : "Akun Yoosee P2P belum diatur. Masukkan username dan password Yoosee dari Manager > Pengaturan TV > P2P.");return;}'
if s.count(anchor) != 1:
    raise RuntimeError("P2P status menu insertion anchor mismatch")
s = s.replace(anchor, replacement, 1)
edit(p,
     'if("p2p".equals(m)){status.setText("P2P terkunci • gunakan HLS");return;}',
     'if("p2p".equals(m)){status.setText(PbsYooseeP2pVault.hasCredentials(activity) ? "P2P terkunci • akun Yoosee tersimpan" : "P2P terkunci • atur akun Yoosee di Manager");return;}',
     "P2P gate reports separate credential status")

# Launcher contains a code change, so advance its version while preserving
# application ID, release key, and the Manager's independent version track.
p = Path("launcher/app/build.gradle")
s = p.read_text()
if s.count("versionCode 54") != 1 or s.count("versionName '3.9.9'") != 1:
    raise RuntimeError("Launcher v1.0.44 baseline mismatch")
p.write_text(s.replace("versionCode 54", "versionCode 55", 1)
              .replace("versionName '3.9.9'", "versionName '3.10.0'", 1))

receiver = (J / "PbsManagerSettings.java").read_text()
cctv = (J / "PbsCctv.java").read_text()
checks = {
    "P2P uses a separate Android Keystore AES-GCM vault": "AndroidKeyStore" in vault and "AES/GCM/NoPadding" in vault and "pbs_yoosee_p2p_aes_v1" in vault,
    "P2P preferences and key differ from HLS vault": "pbs_yoosee_p2p_secure_v1" in vault and "pbs_cctv_secure_v1" not in vault,
    "Receiver imports P2P credentials only into P2P vault": "PbsYooseeP2pVault.save(context, p2pUsername, p2pPassword)" in receiver and "PbsCctvVault.saveCredentials(context, p2pUsername, p2pPassword)" not in receiver,
    "Receiver supports explicit P2P credential removal": "PbsYooseeP2pVault.clear(context)" in receiver,
    "HLS viewer login remains separate": "PbsCctvVault.saveCredentials(context, cctvUsername, cctvPassword)" in receiver,
    "Native P2P playback gate remains closed": 'if("p2p".equals(m))' in cctv and "P2P terkunci" in cctv,
    "P2P credential status is visible without exposing password": "Akun Yoosee P2P: tersimpan" in cctv and "PbsYooseeP2pVault.hasCredentials" in cctv,
    "Launcher version 3.10.0": "versionCode 55" in p.read_text() and "versionName '3.10.0'" in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS v1.0.45 Launcher P2P credential separation checks failed")
print("PBS CleanYourTV Launcher 3.10.0/versionCode 55: separate Yoosee P2P credential vault applied; playback remains capability-gated.")
