package com.gathin.tvhome;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.media3.common.MediaItem;
import androidx.media3.common.Player;
import androidx.media3.common.PlaybackException;
import androidx.media3.exoplayer.ExoPlayer;
import androidx.media3.exoplayer.hls.HlsMediaSource;
import androidx.media3.datasource.okhttp.OkHttpDataSource;
import androidx.media3.ui.PlayerView;
import okhttp3.OkHttpClient;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.URL;
import java.net.HttpURLConnection;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

/** PBS CCTV API client: no cloud password, secret or raw stream lease in preferences or logs. */
@androidx.annotation.OptIn(markerClass = androidx.media3.common.util.UnstableApi.class)
final class PbsCctv {
    static final String ENABLE="widget_cctv", MODE="cctv_mode", CAMERA="cctv_camera_id", QUALITY="cctv_quality", AUTO="cctv_auto_preview", RETRY="cctv_reconnect";
    static final String BASE="https://cctv.pbsgroup.id";
    private static final Handler MAIN=new Handler(Looper.getMainLooper());
    private static final ExecutorService IO=Executors.newSingleThreadExecutor(r->{Thread t=new Thread(r,"pbs-cctv-api");t.setDaemon(true);return t;});
    private static final OkHttpClient MEDIA=new OkHttpClient.Builder().followRedirects(false).followSslRedirects(false).connectTimeout(8,TimeUnit.SECONDS).readTimeout(12,TimeUnit.SECONDS).build();
    private static volatile Session session;
    private static volatile JSONArray cameras=new JSONArray();
    private static final class Session { final String cookie,csrf; Session(String c,String s){cookie=c;csrf=s;} }
    private static final class Reply { final JSONObject json; final String cookie; Reply(JSONObject j,String c){json=j;cookie=c;} }
    private static final class ApiError extends Exception { final int status; ApiError(int s){super("HTTP "+s);status=s;} }
    static boolean validId(String s){return s!=null&&s.matches("[a-f0-9]{64}");}
    static String mode(SharedPreferences p){String m=p.getString(MODE,"hls");return "p2p".equals(m)||"auto".equals(m)?m:"hls";}
    static String quality(SharedPreferences p){return "hd".equals(p.getString(QUALITY,"sd"))?"hd":"sd";}
    private static JSONObject obj(String key,Object val) throws Exception {return new JSONObject().put(key,val);}
    private static Reply request(String path,JSONObject body,Session auth) throws Exception {
        if (!path.matches("/api/(login|logout|state|stream|stop|stream/status\\?id=[a-f0-9]{64})")) throw new IllegalArgumentException("API path denied");
        HttpURLConnection c=(HttpURLConnection)new URL(BASE+path).openConnection();
        c.setInstanceFollowRedirects(false); c.setConnectTimeout(8000); c.setReadTimeout(12000); c.setUseCaches(false);c.setRequestProperty("Accept","application/json");
        if(auth!=null){c.setRequestProperty("Cookie",auth.cookie);if(body!=null)c.setRequestProperty("x-csrf-token",auth.csrf);}
        try {
            if(body!=null){c.setRequestMethod("POST");c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");byte[] data=body.toString().getBytes(StandardCharsets.UTF_8);c.setFixedLengthStreamingMode(data.length);try(java.io.OutputStream out=c.getOutputStream()){out.write(data);}}
            int status=c.getResponseCode();if(status!=200)throw new ApiError(status);
            ByteArrayOutputStream out=new ByteArrayOutputStream();try(InputStream in=c.getInputStream()){byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1){if(out.size()+n>4*1024*1024)throw new java.io.IOException("Response too large");out.write(b,0,n);}}
            String cookie="";for(java.util.Map.Entry<String,java.util.List<String>> h:c.getHeaderFields().entrySet())if("Set-Cookie".equalsIgnoreCase(h.getKey()))for(String v:h.getValue()){String x=v.split(";",2)[0];if(x.matches("pbs_session=[a-f0-9]{64}"))cookie=x;}
            return new Reply(new JSONObject(new String(out.toByteArray(),StandardCharsets.UTF_8)),cookie);
        }finally{c.disconnect();}
    }
    private static void error(Activity a,String message){if(!a.isFinishing())new AlertDialog.Builder(a).setTitle("PBS CCTV").setMessage(message).setPositiveButton("OK",null).show();}
    private static String name(String id){JSONArray arr=cameras;for(int i=0;i<arr.length();i++){JSONObject c=arr.optJSONObject(i);if(c!=null&&id.equals(c.optString("id")))return c.optString("name","CCTV");}return "CCTV";}
    private static boolean permitted(String id){JSONArray arr=cameras;for(int i=0;i<arr.length();i++){JSONObject c=arr.optJSONObject(i);if(c!=null&&id.equals(c.optString("id"))&&c.optBoolean("enabled"))return true;}return false;}
    private static void registry(Session s)throws Exception{JSONArray raw=request("/api/state",null,s).json.getJSONArray("cameras");JSONArray filtered=new JSONArray();for(int i=0;i<raw.length();i++){JSONObject c=raw.optJSONObject(i);if(c!=null&&validId(c.optString("id"))&&c.optBoolean("enabled"))filtered.put(new JSONObject().put("id",c.optString("id")).put("name",c.optString("name","CCTV")).put("site",c.optString("site")).put("enabled",true));}cameras=filtered;}
    static void settings(Activity a,SharedPreferences p,Runnable changed){
        String[] options={"Login akun viewer lokal PBS CCTV","Pilih kamera dari PBS CCTV","Metode koneksi","Kualitas SD / HD","Auto preview: "+(p.getBoolean(AUTO,false)?"ON":"OFF"),"Auto reconnect: "+(p.getBoolean(RETRY,true)?"ON":"OFF"),"Logout sesi CCTV"};
        new AlertDialog.Builder(a).setTitle("CCTV • "+name(p.getString(CAMERA,""))).setItems(options,(d,i)->{
            if(i==0){loginDialog(a,p,changed);return;}
            if(i==1){select(a,p,changed);return;}
            if(i==2){String[] values={"hls","p2p","auto"};String[] labels={"PBS CCTV HLS","Yoosee P2P (belum tersedia)","Auto (HLS saat P2P belum tersedia)"};new AlertDialog.Builder(a).setTitle("Metode koneksi").setSingleChoiceItems(labels,java.util.Arrays.asList(values).indexOf(mode(p)),(dd,k)->{p.edit().putString(MODE,values[k]).apply();dd.dismiss();changed.run();}).setNegativeButton("Batal",null).show();return;}
            if(i==3){new AlertDialog.Builder(a).setTitle("Kualitas").setItems(new String[]{"SD","HD"},(dd,k)->{p.edit().putString(QUALITY,k==0?"sd":"hd").apply();changed.run();}).show();return;}
            if(i==4||i==5){String key=i==4?AUTO:RETRY;p.edit().putBoolean(key,!p.getBoolean(key,i==5)).apply();changed.run();return;}
            if(i==6){Session old=session;session=null;cameras=new JSONArray();changed.run();if(old!=null)IO.execute(()->{try{request("/api/logout",new JSONObject(),old);}catch(Exception ignored){}});}
        }).setNegativeButton("Tutup",null).show();
    }
    private static void loginDialog(Activity a,SharedPreferences p,Runnable changed){
        LinearLayout form=new LinearLayout(a);form.setOrientation(LinearLayout.VERTICAL);int pad=(int)(20*a.getResources().getDisplayMetrics().density);form.setPadding(pad,0,pad,0);
        EditText user=new EditText(a),pass=new EditText(a);user.setHint("Username viewer PBS CCTV");user.setSingleLine(true);pass.setHint("Password");pass.setSingleLine(true);pass.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);form.addView(user);form.addView(pass);
        new AlertDialog.Builder(a).setTitle("Login PBS CCTV").setMessage("Gunakan akun viewer dengan ACL kamera. Sesi hanya disimpan dalam memori TV; password tidak disimpan.").setView(form).setNegativeButton("Batal",null).setPositiveButton("Login",(d,w)->{String u=user.getText().toString().trim(),pw=pass.getText().toString();pass.setText("");if(u.isEmpty()||pw.isEmpty())return;IO.execute(()->{try{Reply r=request("/api/login",new JSONObject().put("username",u).put("password",pw),session);String csrf=r.json.optString("csrf");if(r.cookie.isEmpty()||!csrf.matches("[a-f0-9]{64}"))throw new IllegalStateException("Invalid session");Session s=new Session(r.cookie,csrf);session=s;registry(s);MAIN.post(()->{if(!a.isFinishing()){changed.run();showCameras(a,p,changed);}});}catch(Exception e){MAIN.post(()->error(a,"Login atau sinkronisasi gagal. Periksa akun, jaringan dan izin kamera."));}});}).show();
    }
    private static void select(Activity a,SharedPreferences p,Runnable changed){Session s=session;if(s==null){loginDialog(a,p,changed);return;}IO.execute(()->{try{registry(s);MAIN.post(()->{if(!a.isFinishing()&&session==s)showCameras(a,p,changed);});}catch(Exception e){if(e instanceof ApiError&&((ApiError)e).status==401&&session==s)session=null;MAIN.post(()->error(a,"Daftar kamera gagal. Login ulang bila sesi berakhir."));}});}
    private static void showCameras(Activity a,SharedPreferences p,Runnable changed){JSONArray list=cameras;ArrayList<String> labels=new ArrayList<>(),ids=new ArrayList<>();for(int i=0;i<list.length();i++){JSONObject c=list.optJSONObject(i);if(c!=null){ids.add(c.optString("id"));labels.add(c.optString("name")+" • "+c.optString("site"));}}if(ids.isEmpty()){error(a,"Tidak ada kamera aktif yang diizinkan untuk akun ini.");return;}new AlertDialog.Builder(a).setTitle("Kamera PBS CCTV").setSingleChoiceItems(labels.toArray(new String[0]),ids.indexOf(p.getString(CAMERA,"")),(d,k)->{p.edit().putString(CAMERA,ids.get(k)).apply();d.dismiss();changed.run();}).setNegativeButton("Batal",null).show();}
    static final class Widget {
        final Activity activity;final SharedPreferences prefs;final FrameLayout card;final PlayerView surface;final TextView status;final TextView title;final Handler h=new Handler(Looper.getMainLooper());
        ExoPlayer player;Session active;String lease="",key="";int generation=0,attempts=0;boolean pending=false,closed=false,manual=false,blocked=false;AlertDialog full;PlayerView fullSurface;
        final Runnable tick=new Runnable(){public void run(){if(closed)return;refresh();h.postDelayed(this,1000);}};
        Widget(Activity a,SharedPreferences p){activity=a;prefs=p;card=new FrameLayout(a);card.setBackgroundColor(0xFF101820);card.setFocusable(true);card.setClickable(true);surface=new PlayerView(a);surface.setUseController(false);surface.setFocusable(false);surface.setClickable(false);card.addView(surface,new FrameLayout.LayoutParams(-1,-1));title=label(a,12);FrameLayout.LayoutParams top=new FrameLayout.LayoutParams(-1,-2,Gravity.TOP);card.addView(title,top);status=label(a,10);FrameLayout.LayoutParams bottom=new FrameLayout.LayoutParams(-1,-2,Gravity.BOTTOM);card.addView(status,bottom);card.setVisibility(View.GONE);card.setOnClickListener(v->{if(player!=null&&player.isPlaying()){fullscreen();return;}if(session==null||!validId(p.getString(CAMERA,""))){settings(a,p,()->refresh());return;}if("p2p".equals(mode(p))){settings(a,p,()->refresh());return;}blocked=false;attempts=0;manual=true;refresh();});card.setOnLongClickListener(v->{settings(a,p,()->refresh());return true;});h.post(tick);}
        static TextView label(Activity a,int size){TextView t=new TextView(a);t.setTextSize(size);t.setTextColor(Color.WHITE);t.setBackgroundColor(0xB0000000);t.setMaxLines(2);t.setEllipsize(android.text.TextUtils.TruncateAt.END);t.setPadding(8,4,8,4);return t;}
        void refresh(){if(closed)return;boolean enabled=prefs.getBoolean(ENABLE,false);card.setVisibility(enabled?View.VISIBLE:View.GONE);String id=prefs.getString(CAMERA,"");String m=mode(prefs),q=quality(prefs);Session s=session;String next=id+"|"+m+"|"+q+"|"+prefs.getBoolean(AUTO,false);if(!next.equals(key)||active!=null&&active!=s){stop("RECONNECT");key=next;manual=false;blocked=false;attempts=0;}title.setText("CCTV • "+name(id));if(!enabled||activity.isFinishing()||(!card.isShown()&&full==null)||card.getWindowVisibility()!=View.VISIBLE){if(player!=null||pending||!lease.isEmpty())stop("NAVIGATION");manual=false;return;}if("p2p".equals(m)){status.setText("P2P belum tersedia • pilih HLS");return;}if(s==null){status.setText("Login PBS CCTV • OK");return;}if(!validId(id)){status.setText("Pilih kamera • OK");return;}if(player!=null||pending||blocked)return;if(!manual&&!prefs.getBoolean(AUTO,false)){status.setText("HLS • OK untuk mulai");return;}if(attempts>=3){blocked=true;status.setText("HLS gagal • OK untuk ulang");return;}start(s,id,q,!manual,m);}
        private void start(Session s,String id,String q,boolean auto,String m){pending=true;active=s;int g=++generation;attempts++;status.setText("auto".equals(m)?"P2P belum tersedia • menyiapkan HLS":"Menyiapkan HLS...");IO.execute(()->{String l="";try{registry(s);if(!permitted(id))throw new ApiError(403);JSONObject data=request("/api/stream",new JSONObject().put("id",id).put("quality",q).put("preview",true).put("auto",auto),s).json;l=data.optString("id");if(!validId(l)||!data.optString("url").equals("/media/"+l+"/index.m3u8"))throw new IllegalStateException("Invalid media route");String finalLease=l;MAIN.post(()->{if(g!=generation||closed||session!=s){release(s,finalLease,"CANCELLED");return;}lease=finalLease;poll(g,s,finalLease,0);});}catch(Exception e){if(validId(l))release(s,l,"CANCELLED");boolean auth=e instanceof ApiError&&(((ApiError)e).status==401||((ApiError)e).status==403);if(e instanceof ApiError&&((ApiError)e).status==401&&session==s)session=null;MAIN.post(()->{if(g==generation)failed(auth?"Login / izin kamera diperlukan":"HLS belum tersedia",!auth);});}});}
        private void poll(int g,Session s,String l,int count){if(g!=generation||closed)return;IO.execute(()->{try{JSONObject data=request("/api/stream/status?id="+l,null,s).json;MAIN.post(()->{if(g!=generation||closed)return;if(data.optBoolean("terminal")){failed("Stream berakhir",true);return;}if(data.optBoolean("ready")){play(s,l,g);return;}if(count>=24){failed("HLS belum siap",true);return;}h.postDelayed(()->poll(g,s,l,count+1),2000);});}catch(Exception e){MAIN.post(()->{if(g==generation)failed("Status stream gagal",false);});}});}
        private void play(Session s,String l,int g){if(g!=generation||closed)return;try{OkHttpClient client=MEDIA.newBuilder().addInterceptor(chain->{okhttp3.HttpUrl u=chain.request().url();if(!u.isHttps()||!u.host().equals("cctv.pbsgroup.id")||u.port()!=443||!u.encodedPath().matches("/media/"+l+"/(index\\.m3u8|s[0-9]{9}\\.ts)"))throw new java.io.IOException("Media origin/path rejected");return chain.proceed(chain.request().newBuilder().header("Cookie",s.cookie).build());}).build();player=new ExoPlayer.Builder(activity).build();surface.setPlayer(player);player.setVolume(0f);player.addListener(new Player.Listener(){@Override public void onRenderedFirstFrame(){if(g==generation){status.setText("LIVE • HLS");attempts=0;}}@Override public void onPlayerError(PlaybackException e){if(g==generation)failed("Playback HLS gagal",true);}});player.setMediaSource(new HlsMediaSource.Factory(new OkHttpDataSource.Factory(client)).createMediaSource(MediaItem.fromUri(BASE+"/media/"+l+"/index.m3u8")));player.prepare();player.play();pending=false;}catch(Exception e){failed("Player belum siap",true);}}
        private void failed(String message,boolean retry){stop("PLAYER_FAILURE");blocked=true;status.setText(message+" • OK");if(retry&&prefs.getBoolean(RETRY,true)&&attempts<3){h.postDelayed(()->{if(!closed){blocked=false;refresh();}},Math.min(20000,5000*attempts));}}
        private void fullscreen(){if(player==null||full!=null)return;fullSurface=new PlayerView(activity);fullSurface.setUseController(false);full=new AlertDialog.Builder(activity).setTitle(name(prefs.getString(CAMERA,""))+" • HLS").setView(fullSurface).setPositiveButton("Tutup",null).create();full.setOnDismissListener(d->{if(player!=null)PlayerView.switchTargetView(player,fullSurface,surface);full=null;fullSurface=null;});PlayerView.switchTargetView(player,surface,fullSurface);full.show();if(full.getWindow()!=null)full.getWindow().setLayout(-1,-1);}
        private void stop(String reason){generation++;pending=false;if(full!=null)full.dismiss();if(player!=null){surface.setPlayer(null);player.release();player=null;}String old=lease;Session s=active;lease="";active=null;if(s!=null&&validId(old))release(s,old,reason);}
        void close(){closed=true;h.removeCallbacksAndMessages(null);stop("NAVIGATION");}
    }
    private static void release(Session s,String l,String reason){IO.execute(()->{try{request("/api/stop",new JSONObject().put("id",l).put("reason",reason),s);}catch(Exception ignored){}});}
}
