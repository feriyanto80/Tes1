from pathlib import Path
import re
J=Path("launcher/app/src/main/java/com/gathin/tvhome")
def edit(p,a,b,count=1):
    s=p.read_text();assert s.count(a)==count,(str(p),a[:120],s.count(a),count);p.write_text(s.replace(a,b))
p=J/"PbsLoopVideoView.java"
edit(p,"    private int failures,videoWidth,videoHeight;","""    private int failures,videoWidth,videoHeight,durationMs,lastPosition=-1,loopCount;
    private boolean softPending;
    private long softAt,lastPositionAt,lastRecoveryLog;""")
edit(p,"""            }else if(now-Math.max(lastFrame,startedAt)>5000){
                scheduleRetry("no decoded frame for 5s");
            }
            if(wanted&&!closed&&isAvailable())handler.postDelayed(this,1000);""","""            }else{
                inspectPlayback(now);
            }
            if(wanted&&!closed&&isAvailable())handler.postDelayed(this,500);""")
edit(p,"    PbsLoopVideoView(Context context){","""    private void inspectPlayback(long now){
        MediaPlayer p=player;
        if(p==null||!prepared)return;
        try{
            int position=p.getCurrentPosition();
            if(position!=lastPosition){lastPosition=position;lastPositionAt=now;}
            long frameGap=now-Math.max(lastFrame,startedAt);
            long positionGap=now-Math.max(lastPositionAt,startedAt);
            boolean nearEnd=durationMs>0&&position>=Math.max(0,durationMs-350);
            if(softPending){
                if(now-softAt>=2200)scheduleRetry("soft recovery timed out");
                return;
            }
            if(nearEnd&&!p.isPlaying()&&frameGap>=500){
                restartLoop(p,"end position");
            }else if(frameGap>=2000&&positionGap>=1200){
                softRecover(p,position,nearEnd);
            }else if(frameGap>=4000){
                // Some vendor decoders advance the clock but never deliver a new frame.
                softRecover(p,position,nearEnd);
            }
        }catch(RuntimeException e){scheduleRetry("inspect "+e.getClass().getSimpleName());}
    }
    private void restartLoop(MediaPlayer p,String reason){
        if(player!=p||!wanted||closed)return;
        softPending=true;softAt=SystemClock.elapsedRealtime();startedAt=softAt;
        lastPosition=-1;lastPositionAt=softAt;
        try{
            // Completion is explicit: start() in PlaybackCompleted restarts from zero.
            if("completion".equals(reason))p.start();
            else {p.seekTo(0);p.start();}
            loopCount++;
            if(loopCount==1||loopCount%20==0)Log.i(TAG,"loop "+loopCount+" via "+reason);
        }catch(RuntimeException e){scheduleRetry("loop restart failed");}
    }
    private void softRecover(MediaPlayer p,int position,boolean nearEnd){
        if(player!=p||!wanted||closed)return;
        softPending=true;softAt=SystemClock.elapsedRealtime();
        int target=nearEnd?0:Math.max(0,position);
        Log.w(TAG,"soft recovery at "+position+"/"+durationMs+" ms");
        try{
            if(p.isPlaying())p.pause();
            p.seekTo(target);
            p.start();
        }catch(RuntimeException e){scheduleRetry("soft recovery failed");}
    }
    PbsLoopVideoView(Context context){""")
edit(p,"        player=mp;openedAt=SystemClock.elapsedRealtime();lastFrame=0;","""        player=mp;openedAt=SystemClock.elapsedRealtime();lastFrame=0;
        softPending=false;lastPosition=-1;lastPositionAt=openedAt;durationMs=0;""")
edit(p,"                    p.setLooping(true);p.setVolume(0f,0f);","""                    // Explicit completion avoids the OEM native-loop stall seen on SHARP.
                    p.setLooping(false);p.setVolume(0f,0f);durationMs=p.getDuration();""")
edit(p,"""                // Native looping normally suppresses completion. OEM fallback: restart now.
                try{p.seekTo(0);p.start();startedAt=SystemClock.elapsedRealtime();}
                catch(RuntimeException e){scheduleRetry("completion restart");}""","""                restartLoop(p,"completion");""")
edit(p,"            mp.setLooping(true);","            mp.setLooping(false);")
edit(p,"        MediaPlayer old=player;player=null;prepared=false;","        MediaPlayer old=player;player=null;prepared=false;softPending=false;")
edit(p,"        if(timestamp!=lastTimestamp){lastTimestamp=timestamp;lastFrame=SystemClock.elapsedRealtime();failures=0;}","""        if(timestamp!=lastTimestamp){
            lastTimestamp=timestamp;lastFrame=SystemClock.elapsedRealtime();failures=0;
            if(softPending&&lastFrame>softAt){
                softPending=false;
                if(lastFrame-lastRecoveryLog>10000){
                    Log.i(TAG,"frame recovered after "+(lastFrame-softAt)+" ms");lastRecoveryLog=lastFrame;
                }
            }
        }""")
s=p.read_text().replace("handler.postDelayed(watchdog,1000)","handler.postDelayed(watchdog,500)")
p.write_text(s)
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
print("PASS: explicit completion loop; soft then hard recovery; HTTP diagnostics and bounded backoff; Launcher 3.7.4")
