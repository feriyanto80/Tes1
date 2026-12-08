from pathlib import Path

J = Path("launcher/app/src/main/java/com/gathin/tvhome")

def edit(path, old, new, label):
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

p = J / "PbsCctvVault.java"
s = p.read_text()
old = '''        if (username == null || username.trim().isEmpty() || password == null || password.isEmpty()
                || password.length() > 256 || !cookie.matches("pbs_session=[a-f0-9]{64}")
                || !csrf.matches("[a-f0-9]{64}"))
            throw new IllegalArgumentException("PBS CCTV credential/session invalid");'''
new = '''        if (username == null || username.trim().isEmpty() || username.length() > 120
                || password == null || password.isEmpty() || password.length() > 256
                || ((!cookie.isEmpty() || !csrf.isEmpty())
                    && (!cookie.matches("pbs_session=[a-f0-9]{64}") || !csrf.matches("[a-f0-9]{64}"))))
            throw new IllegalArgumentException("PBS CCTV credential/session invalid");'''
if s.count(old) != 1:
    raise RuntimeError("TV vault validation anchor mismatch")
s = s.replace(old, new, 1)
anchor = "    static void clear(Context c) {"
if s.count(anchor) != 1:
    raise RuntimeError("TV vault clear insertion anchor missing")
s = s.replace(anchor, '''    static void saveCredentials(Context c, String username, String password) throws Exception {
        save(c, username, password, "", "");
    }

''' + anchor, 1)
p.write_text(s)

p = J / "PbsCctv.java"
s = p.read_text()
anchor = "    private static volatile long authRetryAt = 0L;"
if s.count(anchor) != 1:
    raise RuntimeError("CCTV auth retry anchor mismatch")
s = s.replace(anchor, anchor + '''
    private static volatile int authGeneration = 0;

    static void credentialsUpdated() {
        Session previous = session;
        session = null;
        cameras = new JSONArray();
        authRetryAt = 0L;
        authGeneration++;
        authPending = false;
        if (previous != null) IO.execute(() -> {
            try { request("/api/logout", new JSONObject(), previous); }
            catch (Exception ignored) {}
        });
    }
''', 1)
p.write_text(s)
edit(p,
     "        authPending = true;\n        final Context app = context.getApplicationContext();",
     "        authPending = true;\n        final int generation = authGeneration;\n        final Context app = context.getApplicationContext();",
     "generation guard for Manager credential changes")
edit(p,
     "                final Session accepted = restored;\n                session = accepted;",
     "                if (generation != authGeneration) return;\n                final Session accepted = restored;\n                session = accepted;",
     "reject stale authentication result")
edit(p,
     "                MAIN.post(() -> {\n                    authPending = false;\n                    if (ready != null && session == accepted) ready.run();\n                });",
     "                MAIN.post(() -> {\n                    if (generation != authGeneration) return;\n                    authPending = false;\n                    if (ready != null && session == accepted) ready.run();\n                });",
     "guard authentication completion")
edit(p,
     "                authRetryAt = System.currentTimeMillis() + 30_000L;\n                android.util.Log.w(\"PBS_CCTV\",",
     "                if (generation == authGeneration) authRetryAt = System.currentTimeMillis() + 30_000L;\n                android.util.Log.w(\"PBS_CCTV\",",
     "guard authentication retry state")
edit(p,
     "                MAIN.post(() -> authPending = false);",
     "                MAIN.post(() -> { if (generation == authGeneration) authPending = false; });",
     "guard authentication pending state")

p = J / "PbsManagerSettings.java"
s = p.read_text()
old = "        JSONObject j = new JSONObject(new String(buffer.toByteArray(), StandardCharsets.UTF_8));"
new = '''        byte[] payloadBytes = buffer.toByteArray();
        if (!payload.delete()) throw new IllegalStateException("Payload Manager tidak dapat dihapus setelah dibaca.");
        JSONObject j = new JSONObject(new String(payloadBytes, StandardCharsets.UTF_8));
        java.util.Arrays.fill(payloadBytes, (byte) 0);'''
if s.count(old) != 1:
    raise RuntimeError("Manager payload read/delete anchor mismatch")
s = s.replace(old, new, 1)
anchor = '''        SharedPreferences.Editor e = p.edit();
        boolean footballChanged = false;'''
replacement = '''        String cctvUsername = null;
        String cctvPassword = null;
        if (j.has("cctv_username") || j.has("cctv_password")) {
            if (!j.has("cctv_username") || !j.has("cctv_password"))
                throw new IllegalArgumentException("Kredensial CCTV Manager tidak lengkap.");
            cctvUsername = j.optString("cctv_username", "").trim();
            cctvPassword = j.optString("cctv_password", "");
            if (cctvUsername.isEmpty() || cctvUsername.length() > 120
                    || cctvPassword.isEmpty() || cctvPassword.length() > 256)
                throw new IllegalArgumentException("Kredensial CCTV Manager tidak valid.");
        }

        SharedPreferences.Editor e = p.edit();
        boolean footballChanged = false;'''
if s.count(anchor) != 1:
    raise RuntimeError("Manager credential validation insertion anchor mismatch")
s = s.replace(anchor, replacement, 1)
anchor = '        if (!e.commit()) throw new IllegalStateException("Launcher gagal menyimpan pengaturan Manager.");'
replacement = anchor + '''
        if (cctvUsername != null) {
            PbsCctvVault.saveCredentials(context, cctvUsername, cctvPassword);
            PbsCctv.credentialsUpdated();
        }'''
if s.count(anchor) != 1:
    raise RuntimeError("TV credential vault commit anchor mismatch")
s = s.replace(anchor, replacement, 1)
old = "        if (!payload.delete()) payload.deleteOnExit();"
if s.count(old) != 1:
    raise RuntimeError("Late plaintext payload deletion anchor mismatch")
s = s.replace(old, "        // Payload was deleted immediately after read; no plaintext credential file remains.", 1)
p.write_text(s)

p = J / "HomeWidgets.java"
s = p.read_text()
edit(p,
     "        Runnable bind = () -> {\n            netflixRank.setText(\"#\" + entry.rank);",
     "        Runnable bind = () -> {\n            netflixPoster.setScaleType(android.widget.ImageView.ScaleType.CENTER_CROP);\n            netflixRank.setText(\"#\" + entry.rank);",
     "Netflix full-cover image scale")
edit(p, "Badges.show(netflixPoster, entry.posterUrl, io, main, true);",
     "Badges.show(netflixPoster, entry.posterUrl, io, main, false);",
     "remove circular Netflix placeholder")
edit(p, """            else
                netflixPoster.setImageResource(R.drawable.badge_placeholder);""",
     """            else
                netflixPoster.setImageDrawable(null);""",
     "remove circular Netflix fallback drawable")
edit(p, "Badges.show(netflixPoster, result, io, main, true);",
     "Badges.show(netflixPoster, result, io, main, false);",
     "full-cover Netflix image load")

p = J / "Badges.java"
s = p.read_text()
anchor = "        if (url.startsWith(\"https://a.espncdn.com/i/\")) {"
if s.count(anchor) != 1:
    raise RuntimeError("Netflix CDN sizing insertion anchor mismatch")
s = s.replace(anchor, '''        if (url.contains(".nflximg.net/") || url.contains(".nflxso.net/")) return url;
''' + anchor, 1)
anchor = '            c.setRequestProperty("User-Agent", "cleanyourtv-home-widgets");'
if s.count(anchor) != 1:
    raise RuntimeError("Netflix CDN request header anchor mismatch")
s = s.replace(anchor, anchor + '''
            if (url.contains(".nflximg.net/") || url.contains(".nflxso.net/")) {
                c.setRequestProperty("Referer", "https://www.netflix.com/");
                c.setRequestProperty("Accept", "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8");
            }''', 1)
old = "if (buf.size() > 1024 * 1024) return null;"
if s.count(old) != 1:
    raise RuntimeError("Netflix image byte-limit anchor mismatch")
s = s.replace(old, "if (buf.size() > 4 * 1024 * 1024) return null;", 1)
p.write_text(s)

p = J / "HomeWidgets.java"
s = p.read_text()
edit(p, 'String candidate = metaContent(html, "og:image");',
     'String candidate = metaContent(html, "og:image").replace("&amp;", "&");',
     "decode official Netflix og:image URL")
edit(p, 'if (!isNetflixArtworkUrl(candidate)) candidate = metaContent(html, "twitter:image");',
     'if (!isNetflixArtworkUrl(candidate)) candidate = metaContent(html, "twitter:image").replace("&amp;", "&");',
     "decode official Netflix twitter:image URL")

p = Path("launcher/app/build.gradle")
s = p.read_text()
if s.count("versionCode 50") != 1 or s.count("versionName '3.9.5'") != 1:
    raise RuntimeError("Launcher v1.0.41 version anchor mismatch")
p.write_text(s.replace("versionCode 50", "versionCode 51", 1)
              .replace("versionName '3.9.5'", "versionName '3.9.6'", 1))

home = (J / "HomeWidgets.java").read_text()
receiver = (J / "PbsManagerSettings.java").read_text()
badges = (J / "Badges.java").read_text()
netflixStart = home.find("private void showNetflixEntry(int index)")
netflixEnd = home.find("private static boolean isNetflixArtworkUrl", netflixStart)
netflixBlock = home[netflixStart:netflixEnd] if netflixStart >= 0 and netflixEnd > netflixStart else ""
checks = {
    "TV imports Manager credentials into Android Keystore AES-GCM": "PbsCctvVault.saveCredentials(context, cctvUsername, cctvPassword)" in receiver,
    "TV invalidates stale in-memory sessions": "credentialsUpdated()" in (J / "PbsCctv.java").read_text(),
    "Manager plaintext payload is deleted before JSON parsing": receiver.index("payload.delete()") < receiver.index("new JSONObject(new String(payloadBytes"),
    "Netflix poster uses CENTER_CROP": "ImageView.ScaleType.CENTER_CROP" in netflixBlock,
    "Netflix circular placeholder is removed": "setImageResource(R.drawable.badge_placeholder)" not in netflixBlock,
    "Netflix image failure does not show badge placeholder": "Badges.show(netflixPoster, result, io, main, false)" in netflixBlock,
    "Netflix CDN has browser headers and 4MB image bound": "https://www.netflix.com/" in badges and "4 * 1024 * 1024" in badges,
    "Launcher v3.9.6": "versionCode 51" in p.read_text() and "versionName '3.9.6'" in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS v1.0.41 Launcher and TV credential bridge checks failed")
print("PBS CleanYourTV v1.0.41 Launcher credential import and Netflix artwork patch applied.")
