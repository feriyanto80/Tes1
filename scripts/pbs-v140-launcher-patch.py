from pathlib import Path
import re

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
p = J / "PbsCctv.java"
s = p.read_text()

def edit(old, new, label):
    global s
    n = s.count(old)
    if n != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {n}: {old[:100]}")
    s = s.replace(old, new, 1)

edit("import android.content.SharedPreferences;", "import android.content.Context;\nimport android.content.SharedPreferences;", "Context import")
if "tv-pair/start|tv-pair/poll|" not in s:
    raise RuntimeError("v1.0.39 pairing endpoint allow-list missing")
s = s.replace("tv-pair/start|tv-pair/poll|", "", 1)

# Remove the entire v1.0.39 pairing dialog/client. TV login uses the existing
# viewer account endpoint and no pairing code or pairing backend API.
start = s.find("    private static String hexBytes(")
end = s.find("    private static void loginDialog(", start)
if start < 0 or end < 0:
    raise RuntimeError("Cannot isolate pairing client block")
s = s[:start] + s[end:]

edit('if(session==null){pairDialog(a,p,()->refresh());return;}',
     'if(session==null){loginDialog(a,p,()->refresh());return;}',
     "replace pairing with direct viewer login")
edit("Belum terhubung • OK untuk pairing", "Login PBS CCTV • OK", "remove pairing prompt")
edit('"Logout sesi CCTV","Pairing dengan Manager"', '"Logout sesi CCTV"', "remove pairing menu")
branch = "if(i==7){pairDialog(a,p,changed);return;}\n            "
if s.count(branch) != 1:
    raise RuntimeError("Pairing settings action missing")
s = s.replace(branch, "", 1)

old = 'if(i==6){Session old=session;session=null;cameras=new JSONArray();changed.run();if(old!=null)IO.execute(()->{try{request("/api/logout",new JSONObject(),old);}catch(Exception ignored){}});}'
new = 'if(i==6){Session old=session;session=null;cameras=new JSONArray();PbsCctvVault.clear(a.getApplicationContext());authRetryAt=0;changed.run();if(old!=null)IO.execute(()->{try{request("/api/logout",new JSONObject(),old);}catch(Exception ignored){}});}'
edit(old, new, "explicit logout clears secure credential vault")

edit("Session s=new Session(r.cookie,csrf);session=s;stage=\"REGISTRY\";registry(s);MAIN.post",
     "Session s=new Session(r.cookie,csrf);session=s;stage=\"REGISTRY\";registry(s);PbsCctvVault.save(a.getApplicationContext(),u,pw,r.cookie,csrf);authRetryAt=0;MAIN.post",
     "save validated login in encrypted vault")

auth = r'''
    private static volatile boolean authPending = false;
    private static volatile long authRetryAt = 0L;

    /** Restore a saved server session, or silently renew it with the encrypted viewer login. */
    private static void ensureSession(Context context, Runnable ready) {
        if (session != null || authPending || System.currentTimeMillis() < authRetryAt
                || !PbsCctvVault.hasCredentials(context)) return;
        authPending = true;
        final Context app = context.getApplicationContext();
        IO.execute(() -> {
            try {
                JSONObject saved = PbsCctvVault.read(app);
                String username = saved.optString("username", "");
                String password = saved.optString("password", "");
                String cookie = saved.optString("cookie", "");
                String csrf = saved.optString("csrf", "");
                Session restored = null;
                if (cookie.matches("pbs_session=[a-f0-9]{64}") && csrf.matches("[a-f0-9]{64}")) {
                    Session candidate = new Session(cookie, csrf);
                    try {
                        registry(candidate);
                        restored = candidate;
                    } catch (ApiError e) {
                        if (e.status != 401) throw e;
                    }
                }
                if (restored == null) {
                    if (username.isEmpty() || password.isEmpty())
                        throw new IllegalStateException("Saved viewer credentials unavailable");
                    Reply reply = request("/api/login",
                            new JSONObject().put("username", username).put("password", password), null);
                    String freshCsrf = reply.json.optString("csrf", "");
                    if (!reply.cookie.matches("pbs_session=[a-f0-9]{64}")
                            || !freshCsrf.matches("[a-f0-9]{64}"))
                        throw new IllegalStateException("Invalid viewer session response");
                    restored = new Session(reply.cookie, freshCsrf);
                    registry(restored);
                    PbsCctvVault.save(app, username, password, reply.cookie, freshCsrf);
                }
                final Session accepted = restored;
                session = accepted;
                authRetryAt = 0L;
                MAIN.post(() -> {
                    authPending = false;
                    if (ready != null && session == accepted) ready.run();
                });
            } catch (Exception e) {
                authRetryAt = System.currentTimeMillis() + 30_000L;
                android.util.Log.w("PBS_CCTV",
                        "Automatic viewer authentication failed: " + e.getClass().getSimpleName());
                MAIN.post(() -> authPending = false);
            }
        });
    }

'''
anchor = "    private static void select(Activity a,SharedPreferences p,Runnable changed){"
if s.count(anchor) != 1:
    raise RuntimeError("CCTV select insertion anchor missing")
s = s.replace(anchor, auth + anchor, 1)

old = 'if(s==null){status.setText("Login PBS CCTV • OK");return;}'
new = '''if(s==null){
            if(PbsCctvVault.hasCredentials(activity)){
                status.setText("Mengautentikasi CCTV otomatis...");
                ensureSession(activity,()->{blocked=false;attempts=0;refresh();});
            }else status.setText("Login PBS CCTV • OK");
            return;
        }'''
edit(old, new, "restore persistent session from widget lifecycle")
p.write_text(s)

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

/** Non-exportable Android Keystore AES-GCM vault; no plaintext fallback. */
final class PbsCctvVault {
    private static final String PREFS = "pbs_cctv_secure_v1";
    private static final String VALUE = "credential_blob";
    private static final String ALIAS = "pbs_cctv_viewer_aes_v1";
    private static final int IV_BYTES = 12;
    private PbsCctvVault() {}

    private static SecretKey key() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if (store.containsAlias(ALIAS)) return (SecretKey) store.getKey(ALIAS, null);
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true).build());
        return generator.generateKey();
    }

    static boolean hasCredentials(Context c) {
        return !c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(VALUE, "").isEmpty();
    }

    static JSONObject read(Context c) throws Exception {
        String encoded = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(VALUE, "");
        if (encoded.isEmpty()) return new JSONObject();
        byte[] packed = Base64.decode(encoded, Base64.NO_WRAP);
        if (packed.length <= IV_BYTES + 16) throw new IllegalStateException("CCTV vault blob invalid");
        byte[] iv = Arrays.copyOfRange(packed, 0, IV_BYTES);
        byte[] ciphertext = Arrays.copyOfRange(packed, IV_BYTES, packed.length);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, iv));
        return new JSONObject(new String(cipher.doFinal(ciphertext), StandardCharsets.UTF_8));
    }

    static void save(Context c, String username, String password, String cookie, String csrf) throws Exception {
        if (username == null || username.trim().isEmpty() || password == null || password.isEmpty()
                || password.length() > 256 || !cookie.matches("pbs_session=[a-f0-9]{64}")
                || !csrf.matches("[a-f0-9]{64}"))
            throw new IllegalArgumentException("PBS CCTV credential/session invalid");
        JSONObject value = new JSONObject().put("username", username.trim()).put("password", password)
                .put("cookie", cookie).put("csrf", csrf);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key());
        byte[] iv = cipher.getIV();
        byte[] encrypted = cipher.doFinal(value.toString().getBytes(StandardCharsets.UTF_8));
        byte[] packed = new byte[iv.length + encrypted.length];
        System.arraycopy(iv, 0, packed, 0, iv.length);
        System.arraycopy(encrypted, 0, packed, iv.length, encrypted.length);
        if (!c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putString(VALUE, Base64.encodeToString(packed, Base64.NO_WRAP)).commit())
            throw new IllegalStateException("PBS CCTV vault persistence failed");
    }

    static void clear(Context c) {
        c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().remove(VALUE).commit();
        try {
            KeyStore store = KeyStore.getInstance("AndroidKeyStore");
            store.load(null);
            if (store.containsAlias(ALIAS)) store.deleteEntry(ALIAS);
        } catch (Exception e) {
            android.util.Log.w("PBS_CCTV", "Vault key cleanup failed: " + e.getClass().getSimpleName());
        }
    }
}
'''
vaultPath = J / "PbsCctvVault.java"
if vaultPath.exists():
    raise RuntimeError("PbsCctvVault.java already exists")
vaultPath.write_text(vault)

# Netflix: ignore the logo image in the Tudum ranking markup and fetch the
# actual title artwork from the official Netflix title-page og:image metadata.
p = J / "HomeWidgets.java"
s = p.read_text()
old = 'out.add(new NetflixEntry(out.size() + 1, title, src, titleId, ""));'
if s.count(old) != 1:
    raise RuntimeError("Netflix HTML parser anchor mismatch")
s = s.replace(old, 'out.add(new NetflixEntry(out.size() + 1, title, "", titleId, ""));', 1)

old = 'o.optString("poster", ""), o.optString("id", ""), o.optString("brief", ""))'
if s.count(old) != 1:
    raise RuntimeError("Netflix cache invalidation anchor mismatch")
s = s.replace(old, '"", o.optString("id", ""), o.optString("brief", ""))', 1)

old = '''            java.util.List<NetflixEntry> parsed = parseNetflixHtml(html);
            if (!parsed.isEmpty()) return parsed;
            return parseNetflixWeeklyJson(html);'''
new = '''            java.util.List<NetflixEntry> parsed = parseNetflixHtml(html);
            java.util.List<NetflixEntry> weekly = parseNetflixWeeklyJson(html);
            if (!weekly.isEmpty()) return weekly;
            return parsed;'''
if s.count(old) != 1:
    raise RuntimeError("Netflix feed fallback anchor mismatch")
s = s.replace(old, new, 1)

start = s.find("    private void showNetflixEntry(int index) {")
end = s.find("    private java.util.List<NetflixEntry> loadNetflixCache", start)
if start < 0 or end < 0:
    marker = s.find("showNetflixEntry")
    raise RuntimeError("Netflix show/load anchors missing; context=" + s[max(0, marker-100):marker+500])
replacement = r'''    private void showNetflixEntry(int index) {
        if (netflixEntries.isEmpty()) return;
        netflixIndex = Math.max(0, Math.min(index, netflixEntries.size() - 1));
        NetflixEntry entry = netflixEntries.get(netflixIndex);
        Runnable bind = () -> {
            netflixRank.setText("#" + entry.rank);
            if (isNetflixArtworkUrl(entry.posterUrl))
                Badges.show(netflixPoster, entry.posterUrl, io, main, true);
            else
                netflixPoster.setImageResource(R.drawable.badge_placeholder);
            fetchNetflixArtworkIfNeeded(entry);
        };
        netflixContent.animate().cancel();
        netflixContent.animate().alpha(0f).setDuration(170).withEndAction(() -> {
            bind.run();
            netflixContent.animate().alpha(1f).setDuration(220).start();
        }).start();
    }

    private static boolean isNetflixArtworkUrl(String value) {
        if (value == null || !value.startsWith("https://")) return false;
        try {
            String host = new java.net.URL(value).getHost().toLowerCase(Locale.ROOT);
            return host.endsWith(".nflximg.net") || host.endsWith(".nflxso.net");
        } catch (Exception ignored) {
            return false;
        }
    }

    private void fetchNetflixArtworkIfNeeded(NetflixEntry entry) {
        if (entry.titleId == null || !entry.titleId.matches("\\d{5,20}")) return;
        final String key = entry.titleId;
        if (!netflixBriefPending.add(key)) return;
        io.execute(() -> {
            String poster = "";
            try {
                String html = getNetflix("https://www.netflix.com/title/" + key, 2 * 1024 * 1024);
                String candidate = metaContent(html, "og:image");
                if (!isNetflixArtworkUrl(candidate)) candidate = metaContent(html, "twitter:image");
                if (isNetflixArtworkUrl(candidate)) poster = candidate;
            } catch (Exception e) {
                android.util.Log.w("PBS_NETFLIX", "Title artwork unavailable for " + entry.title
                        + ": " + e.getClass().getSimpleName());
            }
            final String result = poster;
            main.post(() -> {
                netflixBriefPending.remove(key);
                if (result.isEmpty()) return;
                entry.posterUrl = result;
                saveNetflixCache();
                if (!netflixEntries.isEmpty() && netflixEntries.get(netflixIndex) == entry)
                    Badges.show(netflixPoster, result, io, main, true);
            });
        });
    }

    private java.util.List<NetflixEntry> loadNetflixCache'''
s = s[:start] + replacement + s[end:]
p.write_text(s)

p = J / "Badges.java"
b = p.read_text()
old = 'url.startsWith("https://dnm.nflximg.net/")\n                || url.startsWith("https://occ.a.nflxso.net/")'
new = 'url.contains(".nflximg.net/") || url.contains(".nflxso.net/")'
if b.count(old) != 1:
    raise RuntimeError("Netflix official image-host allow-list anchor mismatch")
p.write_text(b.replace(old, new, 1))

gradle = Path("launcher/app/build.gradle")
g = gradle.read_text()
if g.count("versionCode 49") != 1 or g.count("versionName '3.9.4'") != 1:
    raise RuntimeError("Launcher version anchor mismatch")
gradle.write_text(g.replace("versionCode 49", "versionCode 50", 1)
                    .replace("versionName '3.9.4'", "versionName '3.9.5'", 1))

checks = {
    "No TV pairing endpoint remains": "tv-pair/" not in (J / "PbsCctv.java").read_text()
        and "pairDialog(" not in (J / "PbsCctv.java").read_text(),
    "Keystore vault uses AES-GCM": "AndroidKeyStore" in vaultPath.read_text()
        and "AES/GCM/NoPadding" in vaultPath.read_text(),
    "Automatic TV session restoration is wired": "ensureSession(activity" in (J / "PbsCctv.java").read_text(),
    "Explicit logout clears credentials": "PbsCctvVault.clear" in (J / "PbsCctv.java").read_text(),
    "Netflix Tudum logo is discarded": 'new NetflixEntry(out.size() + 1, title, "", titleId, "")' in s,
    "Netflix title artwork comes from og:image": 'metaContent(html, "og:image")' in s and "fetchNetflixArtworkIfNeeded(entry)" in s,
    "Cached scraped poster is ignored": 'o.optString("poster", "")' not in s,
    "Launcher v3.9.5": "versionCode 50" in gradle.read_text() and "versionName '3.9.5'" in gradle.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.40 launcher patch checks failed")
print("PBS CleanYourTV v1.0.40 launcher patch applied.")
