from pathlib import Path
import re
J=Path("launcher/app/src/main/java/com/gathin/tvhome")
def edit(p,a,b,count=1):
    s=p.read_text();assert s.count(a)==count,(str(p),a[:120],s.count(a),count);p.write_text(s.replace(a,b))
(J/"PbsFootballProviders.java").write_text(r'''package com.gathin.tvhome;

import android.content.Context;
import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;

final class PbsFootballProviders {
    static final String API="api-football", AUTO="auto", SOFA="sofascore";
    static final String KEY="pbs_api_football_key", TEAM="pbs_api_football_team", WIDGET="pbs_sofa_widget";
    static boolean validSource(String s){
        return FootballSource.FOTMOB.equals(s)||FootballSource.GEMINI.equals(s)||API.equals(s)||AUTO.equals(s)||SOFA.equals(s);
    }
    static boolean validKey(String key){return key.matches("[A-Za-z0-9_-]{16,128}");}
    static boolean validWidget(String value){
        try{
            java.net.URI u=new java.net.URI(value);
            return "https".equalsIgnoreCase(u.getScheme())&&"widgets.sofascore.com".equalsIgnoreCase(u.getHost())
                &&u.getUserInfo()==null&&(u.getPort()==-1||u.getPort()==443)&&u.getPath()!=null
                &&u.getPath().matches("/(?:[a-zA-Z-]{2,8}/)?embed/.*")&&value.length()<=2048;
        }catch(Exception e){return false;}
    }
    static String label(String source){
        if(API.equals(source))return "API-Football";
        if(AUTO.equals(source))return "Auto";
        if(SOFA.equals(source))return "Sofascore";
        return FootballSource.GEMINI.equals(source)?"Gemini":"FotMob";
    }
    static boolean configured(Context c,String source){
        SharedPreferences p=FootballSource.prefs(c);
        if(API.equals(source))return validKey(p.getString(KEY,""))&&p.getString(TEAM,"").matches("[0-9]{1,10}");
        if(FootballSource.GEMINI.equals(source))return !p.getString(FootballSource.PREF_GEMINI_KEY,"").isEmpty();
        if(SOFA.equals(source))return validWidget(p.getString(WIDGET,""));
        if(FootballSource.FOTMOB.equals(source))return !p.getString(FootballSource.PREF_TEAM_ID,"").isEmpty()||p.getString(FootballSource.PREF_TEAM_NAME,"").isEmpty();
        return true;
    }
    static String stamp(String body,String provider)throws Exception{
        return new JSONObject(body).put("pbs_provider",provider).toString();
    }
    static long blocked(Context c,String source){
        return FootballSource.prefs(c).getLong("pbs_fb_cooldown_"+source,0);
    }
    static void succeeded(Context c,String source){
        FootballSource.prefs(c).edit().remove("pbs_fb_cooldown_"+source).apply();
    }
    static void failed(Context c,String source,Exception e){
        String m=e.getMessage()==null?"":e.getMessage();
        long delay=m.contains("401")||m.contains("403")?6*3600000L:m.contains("429")||m.contains("kuota")?3600000L:900000L;
        FootballSource.prefs(c).edit().putLong("pbs_fb_cooldown_"+source,System.currentTimeMillis()+delay).apply();
    }
    private static JSONObject get(Context c,String path)throws Exception{
        SharedPreferences p=FootballSource.prefs(c);
        String key=p.getString(KEY,"");
        if(!validKey(key))throw new Exception("API-Football: masukkan API Key di Manager.");
        String day=LocalDate.now(ZoneOffset.UTC).toString();
        int used=day.equals(p.getString("pbs_api_day",""))?p.getInt("pbs_api_used",0):0;
        if(used>=80)throw new Exception("API-Football: batas kuota lokal 80/hari.");
        long now=System.currentTimeMillis();
        if(now-p.getLong("pbs_api_last",0)<1500L)throw new Exception("API-Football: jeda permintaan.");
        p.edit().putString("pbs_api_day",day).putInt("pbs_api_used",used+1).putLong("pbs_api_last",now).apply();
        HttpURLConnection conn=(HttpURLConnection)new URL("https://v3.football.api-sports.io/"+path).openConnection();
        conn.setInstanceFollowRedirects(false);
        conn.setConnectTimeout(10000);conn.setReadTimeout(12000);
        conn.setRequestProperty("x-apisports-key",key);
        try{
            int code=conn.getResponseCode();
            String remaining=conn.getHeaderField("x-ratelimit-requests-remaining");
            if(remaining!=null){try{if(Integer.parseInt(remaining)<=0)p.edit().putInt("pbs_api_used",80).apply();}catch(NumberFormatException ignored){}}
            if(code!=200)throw new Exception("API-Football: HTTP "+code);
            try(InputStream in=conn.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
                byte[] b=new byte[8192];int n;
                while((n=in.read(b))!=-1){if(out.size()+n>4*1024*1024)throw new Exception("API-Football: respons terlalu besar.");out.write(b,0,n);}
                JSONObject json=new JSONObject(out.toString("UTF-8"));
                Object err=json.opt("errors");
                if((err instanceof JSONObject&&((JSONObject)err).length()>0)||(err instanceof JSONArray&&((JSONArray)err).length()>0)){
                    String detail=err.toString().toLowerCase(java.util.Locale.ROOT);
                    if(detail.contains("limit")||detail.contains("quota")||detail.contains("requests"))throw new Exception("API-Football: kuota/rate limit.");
                    if(detail.contains("plan")||detail.contains("season")||detail.contains("subscription"))throw new Exception("API-Football: musim/endpoint tidak tersedia pada paket akun.");
                    throw new Exception("API-Football: parameter atau akun ditolak.");
                }
                if(json.optJSONArray("response")==null)throw new Exception("API-Football: respons tidak valid.");
                return json;
            }
        }finally{conn.disconnect();}
    }
    static String fixtures(Context c,String nativeTeamId)throws Exception{
        String apiId=FootballSource.prefs(c).getString(TEAM,"");
        if(!apiId.matches("[0-9]{1,10}"))throw new Exception("API-Football: pilih tim dari Manager.");
        JSONArray data=get(c,"fixtures?team="+apiId+"&next=12&timezone=UTC").getJSONArray("response");
        ArrayList<JSONObject> events=new ArrayList<>();
        HashSet<String> seen=new HashSet<>();
        for(int i=0;i<data.length();i++){
            JSONObject item=data.optJSONObject(i);if(item==null)continue;
            JSONObject fixture=item.optJSONObject("fixture"),teams=item.optJSONObject("teams"),league=item.optJSONObject("league");
            if(fixture==null||teams==null)continue;
            JSONObject home=teams.optJSONObject("home"),away=teams.optJSONObject("away"),status=fixture.optJSONObject("status");
            if(home==null||away==null||status==null)continue;
            String id=fixture.optString("id"),h=home.optString("id"),a=away.optString("id"),shortStatus=status.optString("short");
            if(!id.matches("[0-9]+")||!seen.add(id)||(!apiId.equals(h)&&!apiId.equals(a)))continue;
            if(shortStatus.matches("PST|CANC|ABD|AWD|WO|SUSP|INT"))continue;
            long sec=fixture.optLong("timestamp",0);if(sec<=0)continue;
            Instant start=Instant.ofEpochSecond(sec);
            if(start.isBefore(Instant.now().minusSeconds(36*3600)))continue;
            boolean finished=shortStatus.matches("FT|AET|PEN");
            boolean live=shortStatus.matches("1H|HT|2H|ET|BT|P|LIVE");
            JSONObject e=new JSONObject().put("idEvent","af-"+id).put("strTimestamp",start.toString())
                .put("noTime","TBD".equals(shortStatus)).put("idHomeTeam",apiId.equals(h)?nativeTeamId:"af-"+h)
                .put("idAwayTeam",apiId.equals(a)?nativeTeamId:"af-"+a).put("strHomeTeam",home.optString("name"))
                .put("strAwayTeam",away.optString("name")).put("strHomeTeamBadge",logo(home)).put("strAwayTeamBadge",logo(away))
                .put("strLeague",league==null?"":league.optString("name")).put("fmStatus",true)
                .put("fmStarted",live||finished).put("fmFinished",finished)
                .put("liveText","HT".equals(shortStatus)?"HT":live&&status.optInt("elapsed",0)>0?status.optInt("elapsed")+"'":"");
            JSONObject goals=item.optJSONObject("goals");
            if((live||finished)&&goals!=null&&!goals.isNull("home")&&!goals.isNull("away")){
                e.put("intHomeScore",goals.optString("home")).put("intAwayScore",goals.optString("away"));
            }
            events.add(e);
        }
        events.sort(Comparator.comparing(e->e.optString("strTimestamp")));
        JSONArray out=new JSONArray();for(JSONObject e:events)out.put(e);
        return new JSONObject().put("events",out).put("pbs_provider",API).toString();
    }
    private static String logo(JSONObject team){
        String value=team.optString("logo");
        return value.startsWith("https://media.api-sports.io/")?value:"";
    }
}
''')
(J/"PbsSofaWidget.java").write_text(r'''package com.gathin.tvhome;
import android.app.Activity;
import android.app.AlertDialog;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebResourceRequest;
import android.widget.Toast;

final class PbsSofaWidget {
    static void show(Activity a){
        String url=FootballSource.prefs(a).getString(PbsFootballProviders.WIDGET,"");
        if(!PbsFootballProviders.validWidget(url)){
            Toast.makeText(a,"Masukkan URL embed resmi Sofascore melalui Manager.",Toast.LENGTH_LONG).show();return;
        }
        WebView web=new WebView(a);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setMixedContentMode(android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){
                return r.isForMainFrame()&&!PbsFootballProviders.validWidget(r.getUrl().toString());
            }
        });
        AlertDialog dialog=new AlertDialog.Builder(a).setTitle("Sofascore • Widget resmi")
            .setView(web).setPositiveButton("Tutup",null).create();
        dialog.setOnDismissListener(d->{web.stopLoading();web.loadUrl("about:blank");web.destroy();});
        dialog.show();
        if(dialog.getWindow()!=null){
            android.util.DisplayMetrics dm=a.getResources().getDisplayMetrics();
            dialog.getWindow().setLayout((int)(dm.widthPixels*.82),(int)(dm.heightPixels*.82));
        }
        web.loadUrl(url);
        web.requestFocus();
    }
}
''')
p=J/"FootballSource.java"
edit(p,'        return GEMINI.equals(prefs(c).getString(PREF_SOURCE, FOTMOB)) ? GEMINI : FOTMOB;','''        String selected=prefs(c).getString(PREF_SOURCE,FOTMOB);
        return PbsFootballProviders.validSource(selected)?selected:FOTMOB;''')
edit(p,'        return GEMINI.equals(source) ? gemini(c, teamId, teamName) : fotmob(teamId);','''        if(PbsFootballProviders.SOFA.equals(source))throw new Exception("Buka widget Sofascore dengan tombol OK.");
        String[] order=PbsFootballProviders.AUTO.equals(source)?
            new String[]{PbsFootballProviders.API,GEMINI,FOTMOB}:new String[]{source};
        Exception last=null;
        for(String provider:order){
            if(!PbsFootballProviders.configured(c,provider)){last=new Exception(PbsFootballProviders.label(provider)+": konfigurasi belum lengkap.");continue;}
            if(PbsFootballProviders.blocked(c,provider)>System.currentTimeMillis()){if(last==null)last=new Exception(PbsFootballProviders.label(provider)+": cooldown aktif.");continue;}
            try{
                String body=PbsFootballProviders.API.equals(provider)?PbsFootballProviders.fixtures(c,teamId):
                    GEMINI.equals(provider)?gemini(c,teamId,teamName):fotmob(teamId);
                PbsFootballProviders.succeeded(c,provider);
                return PbsFootballProviders.stamp(body,provider);
            }catch(Exception e){last=e;PbsFootballProviders.failed(c,provider,e);}
        }
        throw last==null?new Exception("Tidak ada sumber jadwal yang dikonfigurasi."):last;''')
# Gemini must not repeatedly call FotMob badge search when API refuses access.
edit(p,'            String logo = "";\\n'.replace('\\\\n','\\n') if False else '            String logo = "";','''            if(PbsFootballProviders.blocked(c,FOTMOB)>System.currentTimeMillis())return "";
            String logo = "";''')
edit(p,'                return "";   // try again next time','                PbsFootballProviders.failed(c,FOTMOB,ignored);\n                return "";   // back off if badge search fails')
p=J/"PbsManagerSettings.java"
edit(p,'        if (j.has("football_source")) {','''        if(j.has("api_football_key")){
            String key=j.optString("api_football_key","").trim();
            if(!key.isEmpty()&&!PbsFootballProviders.validKey(key))throw new IllegalArgumentException("API-Football key tidak valid.");
            e.putString(PbsFootballProviders.KEY,key);footballChanged=true;
        }
        if(j.has("api_football_team")){
            String id=j.optString("api_football_team","");
            if(!id.isEmpty()&&!id.matches("[0-9]{1,10}"))throw new IllegalArgumentException("ID API-Football tidak valid.");
            e.putString(PbsFootballProviders.TEAM,id);footballChanged=true;
        }
        if(j.has("sofa_widget")){
            String url=j.optString("sofa_widget","");
            if(!url.isEmpty()&&!PbsFootballProviders.validWidget(url))throw new IllegalArgumentException("URL embed Sofascore tidak valid.");
            e.putString(PbsFootballProviders.WIDGET,url);footballChanged=true;
        }
        if (j.has("football_source")) {''')
edit(p,'            if (!FootballSource.FOTMOB.equals(requestedSource) && !FootballSource.GEMINI.equals(requestedSource))','            if (!PbsFootballProviders.validSource(requestedSource))')
p=J/"HomeWidgets.java"
edit(p,'        return FootballSource.source(activity) + ":" + FootballSource.teamId(activity);','''        String source=FootballSource.source(activity);
        if(PbsFootballProviders.API.equals(source)||PbsFootballProviders.AUTO.equals(source))
            return source+":"+FootballSource.teamId(activity)+":"+prefs.getString(PbsFootballProviders.TEAM,"")+":"+FootballSource.teamName(activity);
        return source+":"+FootballSource.teamId(activity);''')
edit(p,'        String teamId = FootballSource.teamId(activity);\n        boolean stale=','''        String teamId = FootballSource.teamId(activity);
        boolean sofa=PbsFootballProviders.SOFA.equals(FootballSource.source(activity));
        ballCard.setFocusable(sofa);ballCard.setClickable(sofa);
        ballCard.setOnClickListener(sofa?v->PbsSofaWidget.show(activity):null);
        if(!sofa){ballCard.setClickable(false);ballCard.setFocusable(false);}
        if(sofa){
            ballKicker.setText("SOFASCORE");
            if(ballSkin!=0){
                fillBallFull(Collections.emptyList(),now);
                TextView empty=skinBallFull.findViewById(R.id.fullEmpty);
                empty.setText("Tekan OK untuk membuka widget resmi");
            }else{
                for(View r:ballRows)r.setVisibility(View.GONE);
                ballEmpty.setVisibility(View.VISIBLE);
                ballEmpty.setText("Tekan OK untuk membuka widget resmi");
            }
            return;
        }
        boolean stale=''')
edit(p,'+(stale?" · CACHE":""));','+(stale?" · CACHE":"") + providerSuffix());')
edit(p,'    private void maybeFetch(Instant now, boolean resumed) {','''    private String providerSuffix(){
        try{
            if(cacheKey().equals(prefs.getString(PREF_MATCHES_KEY,""))){
                String p=new JSONObject(prefs.getString(PREF_MATCHES,"{}")).optString("pbs_provider","");
                if(!p.isEmpty())return " · "+PbsFootballProviders.label(p);
            }
        }catch(Exception ignored){}
        return "";
    }
    private void maybeFetch(Instant now, boolean resumed) {''')
edit(p,'        if (fetching) return;','        if (fetching || PbsFootballProviders.SOFA.equals(FootballSource.source(activity))) return;')
edit(p,'        boolean fotmob = !FootballSource.GEMINI.equals(source);','        boolean fotmob = FootballSource.FOTMOB.equals(source);\n        boolean multi = PbsFootballProviders.API.equals(source)||PbsFootballProviders.AUTO.equals(source);')
edit(p,'        if (t - triedAt < retry && triedAt > fetchedAt) return;','''        if(multi)retry=Math.max(retry,15*60_000L);
        if (t - triedAt < retry && triedAt > fetchedAt) return;''')
edit(p,'        if (!due) return;\n        fetching = true;','''        if(multi && fetchedAt!=0)due=t-fetchedAt>=60*60_000L;
        if (!due) return;
        fetching = true;''')
# Keep native settings usable; Sofa dialog on demand, not background WebView.
p=J/"LauncherSettingsActivity.java"
s=p.read_text()
start=s.index('        sourceChoice.setOnClickListener(v -> {',s.index('private void setUpFootball()'))
end=s.index('        geminiKeyChoice.setOnClickListener',start)
s=s[:start]+'''        sourceChoice.setOnClickListener(v -> {
            String[] values={PbsFootballProviders.AUTO,PbsFootballProviders.API,FootballSource.FOTMOB,FootballSource.GEMINI,PbsFootballProviders.SOFA};
            String[] labels={"Automatic (API-Football / Gemini / FotMob)","API-Football","FotMob","Gemini AI","Sofascore Widget"};
            new android.app.AlertDialog.Builder(this).setTitle("Sumber jadwal bola").setItems(labels,(d,i)->{
                String selected=values[i];
                if(FootballSource.GEMINI.equals(selected)&&!PbsFootballProviders.configured(this,selected)){GeminiSetup.intro(this,refresh);return;}
                if(!PbsFootballProviders.configured(this,selected)){
                    Toast.makeText(this,"Konfigurasikan sumber ini di Manager.",Toast.LENGTH_LONG).show();return;
                }
                choices.edit().putString(FootballSource.PREF_SOURCE,selected).apply();
                HomeWidgets.forgetMatches(this);refreshFootball();
                if(PbsFootballProviders.SOFA.equals(selected))PbsSofaWidget.show(this);
            }).setNegativeButton("Batal",null).show();
        });
'''+s[end:]
s=s.replace('sourceChoice.setText("Sumber jadwal: " + (gemini ? "Gemini" : "FotMob"));','sourceChoice.setText("Sumber jadwal: " + PbsFootballProviders.label(FootballSource.source(this)));')
p.write_text(s)
p=Path("launcher/app/build.gradle");s=p.read_text()
s,n=re.subn(r"versionCode\s+29\b","versionCode 30",s,count=1);assert n==1
s,n=re.subn(r"versionName\s+'3\.7\.4'","versionName '3.7.5'",s,count=1);assert n==1
p.write_text(s)
# Gate against accidental v1.0.19 playback regression.
video=(J/"PbsLoopVideoView.java").read_text()
assert "p.setLooping(true)" in video and "inspectPlayback" not in video and "softPending" not in video
print("PASS: v1.0.18 video engine restored; API-Football adapter; opt-in auto; official Sofa widget; Launcher 3.7.5")
