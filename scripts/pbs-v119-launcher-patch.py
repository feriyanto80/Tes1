from pathlib import Path
import re
J=Path("launcher/app/src/main/java/com/gathin/tvhome")
def edit(p,a,b,count=1):
    s=p.read_text();assert s.count(a)==count,(str(p),a[:120],s.count(a),count);p.write_text(s.replace(a,b))
# v1.0.20 uses unchanged v1.0.18 PbsLoopVideoView; retain football fixes only.
# Preserve HTTP status rather than incorrectly diagnosing all failures as offline.
p=J/"FootballSource.java"
edit(p,'            throw new Exception("FotMob tidak bisa dihubungi");','''            String detail = fotmobFailure(e);
            android.util.Log.w("PBS.Football", detail);
            throw new Exception(detail, e);''')
edit(p,'    /** The fixtures for the chosen source, or an exception with a message fit for the settings screen. */','''    static String fotmobFailure(Exception e) {
        if(e instanceof HttpError){
            int code=((HttpError)e).code;
            if(code==401||code==403) return "FotMob: HTTP "+code+" akses ditolak. Pilih Gemini AI.";
            if(code==429) return "FotMob: HTTP 429 batas permintaan. Coba nanti.";
            if(code>=500) return "FotMob: HTTP "+code+" gangguan server.";
            if(code==404) return "FotMob: HTTP 404 tim/API tidak ditemukan.";
            return "FotMob: HTTP "+code;
        }
        if(e instanceof java.net.SocketTimeoutException)return "FotMob: koneksi timeout.";
        if(e instanceof java.net.UnknownHostException)return "FotMob: DNS tidak tersedia.";
        if(e instanceof javax.net.ssl.SSLException)return "FotMob: koneksi TLS gagal.";
        if(e instanceof org.json.JSONException)return "FotMob: respons API bukan JSON valid.";
        if(e instanceof java.io.IOException)return "FotMob: koneksi/data gagal ("+e.getClass().getSimpleName()+").";
        return "FotMob: gagal ("+e.getClass().getSimpleName()+").";
    }

    /** The fixtures for the chosen source, or an exception with a message fit for the settings screen. */''')
edit(p,'        if (list == null) throw new Exception("FotMob tidak memberi jadwal untuk tim ini");','        if (list == null) throw new Exception("FotMob: format jadwal berubah atau tim tidak tersedia.");')
# Do not evade access restrictions. Back off rather than flood an endpoint returning denial.
p=J/"HomeWidgets.java"
edit(p,"        long retry = inPlay ? 60_000L : RETRY_MS;","""        long retry = inPlay ? 60_000L : RETRY_MS;
        if(fotmob){
            String lastError=prefs.getString(FootballSource.PREF_ERROR,"");
            if(lastError.contains("HTTP 401")||lastError.contains("HTTP 403"))retry=Math.max(retry,6*60*60_000L);
            else if(lastError.contains("HTTP 429"))retry=Math.max(retry,60*60_000L);
            else if(!lastError.isEmpty())retry=Math.max(retry,5*60_000L);
        }""")
edit(p,'        ballKicker.setText("JADWAL " + FootballSource.teamName(activity).toUpperCase(ID));','''        boolean stale=cacheKey().equals(prefs.getString(PREF_MATCHES_KEY,"")) &&
                !prefs.getString(FootballSource.PREF_ERROR,"").isEmpty();
        ballKicker.setText("JADWAL " + FootballSource.teamName(activity).toUpperCase(ID)+(stale?" · CACHE":""));''')
edit(p,'!error.isEmpty() && never ? error : never ?', '!error.isEmpty() ? error : never ?',2)
p=Path("launcher/app/build.gradle");s=p.read_text()
s,n=re.subn(r"versionCode\s+28\b","versionCode 29",s,count=1);assert n==1
s,n=re.subn(r"versionName\s+'3\.7\.3'","versionName '3.7.4'",s,count=1);assert n==1
p.write_text(s)
print("PASS: v1.0.18 playback retained; HTTP diagnostics and bounded backoff; Launcher 3.7.4")
