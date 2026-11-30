from pathlib import Path
import re
J=Path("launcher/app/src/main/java/com/gathin/tvhome")
def edit(name,old,new):
    p=J/name;s=p.read_text()
    assert s.count(old)==1,(name,old[:100],s.count(old))
    p.write_text(s.replace(old,new,1))

# The provider is already restricted to the paired ADB shell.
edit("ThemeFiles.java",'|| "adzan.mp3".equals(name)', '|| "pbs-brand-logo.png".equals(name) || "pbs-brand-logo.json".equals(name)\n                    || "adzan.mp3".equals(name)')
(J/"PbsBrandLogo.java").write_text(r'''package com.gathin.tvhome;
import android.app.Activity;
import android.graphics.BitmapFactory;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.RelativeLayout;
import org.json.JSONObject;
import java.io.File;

final class PbsBrandLogo {
    static void install(Activity a, View settings) {
        View buttons=a.findViewById(R.id.topButtons);
        if (buttons==null || !(buttons.getParent() instanceof RelativeLayout)) return;
        RelativeLayout header=(RelativeLayout)buttons.getParent();
        ImageView logo=new ImageView(a);
        logo.setScaleType(ImageView.ScaleType.FIT_CENTER);
        logo.setFocusable(false); logo.setClickable(false);
        logo.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        logo.setVisibility(View.GONE);
        RelativeLayout.LayoutParams lp=new RelativeLayout.LayoutParams(1,1);
        lp.addRule(RelativeLayout.ALIGN_PARENT_END);
        lp.addRule(RelativeLayout.ALIGN_PARENT_TOP);
        header.addView(logo,lp);
        final float dp=a.getResources().getDisplayMetrics().density;
        final long[] stamp={Long.MIN_VALUE};
        final int[] scale={100};
        final boolean[] enabled={false};
        final View left=a.findViewById(R.id.leftBlock);
        final int originalMin=left==null?0:left.getMinimumHeight();
        Runnable refresh=new Runnable() {
            @Override public void run() {
                if (a.isDestroyed() || a.isFinishing()) return;
                if (a.hasWindowFocus()) {
                    try {
                        File dir=Config.dir(a);
                        if(dir!=null) {
                            File image=new File(dir,"pbs-brand-logo.png"), cfg=new File(dir,"pbs-brand-logo.json");
                            long revision=image.lastModified()*31+cfg.lastModified()*17+image.length();
                            if(revision!=stamp[0]) {
                                stamp[0]=revision; enabled[0]=false;
                                logo.setImageDrawable(null);
                                if(image.isFile() && cfg.isFile() && image.length()<=2097152 && cfg.length()<4096) {
                                    JSONObject json=new JSONObject(new String(java.nio.file.Files.readAllBytes(cfg.toPath()),java.nio.charset.StandardCharsets.UTF_8));
                                    scale[0]=Math.max(40,Math.min(140,json.optInt("size",100)));
                                    if(json.optBoolean("enabled",false)) {
                                        BitmapFactory.Options opt=new BitmapFactory.Options();
                                        opt.inJustDecodeBounds=true;BitmapFactory.decodeFile(image.getPath(),opt);
                                        if(opt.outWidth>0 && opt.outHeight>0 && opt.outWidth<=2048 && opt.outHeight<=2048) {
                                            logo.setImageBitmap(BitmapFactory.decodeFile(image.getPath()));
                                            enabled[0]=logo.getDrawable()!=null;
                                        }
                                    }
                                }
                            }
                            int desired=(int)(44*dp*scale[0]/100f);
                            int available=buttons.getTop()-(int)(5*dp);
                            if(enabled[0] && available<desired && left!=null) {
                                int min=Math.min((int)(108*dp),Math.max(originalMin,buttons.getHeight()+desired+(int)(12*dp)));
                                if(left.getMinimumHeight()!=min) left.setMinimumHeight(min);
                            } else if(!enabled[0] && left!=null && left.getMinimumHeight()!=originalMin) left.setMinimumHeight(originalMin);
                            int h=Math.min(desired,Math.max(0,available));
                            int w=Math.min((int)(172*dp*scale[0]/100f),Math.max(1,header.getWidth()/5));
                            if(enabled[0] && h>=12*dp) {
                                ViewGroup.LayoutParams p=logo.getLayoutParams();
                                if(p.width!=w || p.height!=h){p.width=w;p.height=h;logo.setLayoutParams(p);}
                                logo.setVisibility(View.VISIBLE);
                            } else logo.setVisibility(View.GONE);
                        }
                    } catch(Exception e){logo.setVisibility(View.GONE);}
                }
                header.postDelayed(this,2000);
            }
        };
        header.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener(){
            public void onViewAttachedToWindow(View v){header.removeCallbacks(refresh);header.post(refresh);}
            public void onViewDetachedFromWindow(View v){header.removeCallbacks(refresh);}
        });
        header.post(refresh);
    }
}
''')
edit("MainActivity.java","        View btnSettings = findViewById(R.id.btnSettings);","        View btnSettings = findViewById(R.id.btnSettings);\n        PbsBrandLogo.install(this, btnSettings);")

# Infinite video loop + foreground-only recovery after completion or stalled decoder.
p=J/"WallpaperPlayer.java";s=p.read_text()
def rep(old,new):
    global s
    assert s.count(old)==1,(old[:100],s.count(old));s=s.replace(old,new,1)
rep("    private boolean videoPrepared;","""    private boolean videoPrepared;
    private int pbsLastPosition=-1, pbsStalls=0;
    private final Runnable pbsLoopGuard = new Runnable() {
        public void run() {
            if (!active || closed) return;
            if (videoFile != null && video.getVisibility()==View.VISIBLE) {
                try {
                    int pos=videoPrepared?video.getCurrentPosition():-1;
                    if (!videoPrepared || !video.isPlaying() || pos==pbsLastPosition) pbsStalls++; else pbsStalls=0;
                    pbsLastPosition=pos;
                    if(pbsStalls>=3) {
                        File retry=videoFile;
                        videoPrepared=false;videoFile=null;pbsStalls=0;pbsLastPosition=-1;
                        showVideo(retry);
                    } else if(videoPrepared && !video.isPlaying()) video.start();
                } catch(RuntimeException ignored) {}
            } else {pbsStalls=0;pbsLastPosition=-1;}
            root.postDelayed(this,4000);
        }
    };""")
rep("        video.setOnErrorListener((mp, what, extra) -> {","""        video.setOnCompletionListener(mp -> {
            if(active && !closed && videoFile!=null) {
                try { video.seekTo(0); video.start(); } catch(RuntimeException ignored) {}
            }
        });
        video.setOnErrorListener((mp, what, extra) -> {""")
rep("""            videoPrepared = false;
            videoFile = null;
            video.setVisibility(View.GONE);
            root.setBackgroundColor(backgroundColor);""","""            videoPrepared = false;
            // Keep selected video and visible surface; foreground watchdog retries after backoff.
            pbsStalls=0;
            root.setBackgroundColor(backgroundColor);""")
rep("        active = true;\n        if (videoPrepared","        active = true;\n        root.removeCallbacks(pbsLoopGuard);root.postDelayed(pbsLoopGuard,4000);\n        if (videoPrepared")
rep("        active = false;\n        if (videoPrepared","        active = false;\n        root.removeCallbacks(pbsLoopGuard);\n        if (videoPrepared")
rep("        closed = true;\n        try { video.stopPlayback();","        closed = true;\n        root.removeCallbacks(pbsLoopGuard);\n        try { video.stopPlayback();")
rep("        if (!active || closed || loading || files.isEmpty()) return;","        if (!active || closed || loading || files.isEmpty()) return;\n        if (videoFile!=null && videoFile.isFile() && video.getVisibility()==View.VISIBLE) return;")
p.write_text(s)

# A real online catalogue for Subuh, with explicit source/license and existing download/preview.
p=J/"PbsAdzanOnline.java";s=p.read_text()
old='new String[]{"URL MP3 azan Subuh","File lokal / USB","Hapus pilihan Subuh"}'
assert s.count(old)==1;s=s.replace(old,'new String[]{"Katalog online adzan Subuh","URL MP3 azan Subuh","File lokal / USB","Hapus pilihan Subuh"}')
old='if(i==0)custom(a,true,changed);else if(i==1)AdzanPicker.showLocal(a,true,changed);else remove(a,true,changed);'
assert s.count(old)==1;s=s.replace(old,'if(i==0)catalog(a,true,changed);else if(i==1)custom(a,true,changed);else if(i==2)AdzanPicker.showLocal(a,true,changed);else remove(a,true,changed);')
marker='    static File target(Activity a,boolean subuh) {'
assert s.count(marker)==1
s=s.replace(marker,r'''    static void catalog(Activity a,boolean subuh,Runnable changed) {
        EditText input=new EditText(a); input.setSingleLine(true);input.setText("adhan fajr");
        new AlertDialog.Builder(a).setTitle("Katalog online Subuh (Wikimedia Commons)").setView(input)
          .setMessage("Cari rekaman Subuh; pastikan hasil memang adzan Subuh melalui preview.")
          .setPositiveButton("Cari",(d,w)->{
            String term=input.getText().toString().trim(); if(term.isEmpty())term="adhan fajr";
            final String q=term;
            Toast.makeText(a,"Mencari audio...",Toast.LENGTH_SHORT).show();
            new Thread(()->{
                java.util.ArrayList<String> labels=new java.util.ArrayList<>(),urls=new java.util.ArrayList<>();
                try {
                    String endpoint="https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=35&prop=imageinfo&iiprop=url%7Csize%7Cmime%7Cextmetadata&iiextmetadatafilter=LicenseShortName%7CArtist&gsrsearch="+URLEncoder.encode(q,"UTF-8");
                    HttpURLConnection c=(HttpURLConnection)new URL(endpoint).openConnection();c.setConnectTimeout(12000);c.setReadTimeout(20000);c.setRequestProperty("User-Agent","PBS-CleanYourTV/1.0.16 (Android TV; audio catalogue)");
                    try {
                        org.json.JSONObject pages=new org.json.JSONObject(new String(readCatalog(c),java.nio.charset.StandardCharsets.UTF_8)).optJSONObject("query");
                        pages=pages==null?null:pages.optJSONObject("pages");
                        if(pages!=null) {
                            java.util.Iterator<String> it=pages.keys();
                            while(it.hasNext()&&labels.size()<25) {
                                org.json.JSONObject page=pages.getJSONObject(it.next());
                                org.json.JSONArray infos=page.optJSONArray("imageinfo");if(infos==null||infos.length()==0)continue;
                                org.json.JSONObject info=infos.getJSONObject(0),meta=info.optJSONObject("extmetadata");if(meta==null)continue;
                                org.json.JSONObject lic=meta.optJSONObject("LicenseShortName");String license=lic==null?"":lic.optString("value");
                                String upper=license.toUpperCase(java.util.Locale.ROOT);
                                if(!(upper.contains("CC0")||upper.contains("PUBLIC DOMAIN")||(upper.contains("CC BY")&&!upper.contains("NC"))))continue;
                                String url=info.optString("url");
                                if(!url.startsWith("https://upload.wikimedia.org/")||!info.optString("mime").startsWith("audio/")||info.optLong("size")<32768||info.optLong("size")>MAX)continue;
                                labels.add(page.optString("title").replaceFirst("^File:","")+" ["+license+"]");urls.add(url);
                            }
                        }
                    }finally{c.disconnect();}
                    a.runOnUiThread(()->{
                        if(a.isFinishing()||a.isDestroyed())return;
                        if(labels.isEmpty()){Toast.makeText(a,"Tidak ada audio cocok. Coba kata kunci lain.",Toast.LENGTH_LONG).show();return;}
                        new AlertDialog.Builder(a).setTitle("Pilih audio Subuh").setItems(labels.toArray(new String[0]),(z,i)->download(a,subuh,labels.get(i),urls.get(i),changed)).setNegativeButton("Batal",null).show();
                    });
                }catch(Exception e){a.runOnUiThread(()->Toast.makeText(a,"Katalog gagal dimuat.",Toast.LENGTH_LONG).show());}
            },"pbs-adzan-catalog").start();
          }).setNegativeButton("Batal",null).show();
    }
    private static byte[] readCatalog(HttpURLConnection c)throws IOException{
        if(c.getResponseCode()!=200)throw new IOException("HTTP "+c.getResponseCode());
        try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1){if(out.size()+n>2097152)throw new IOException("Response too large");out.write(b,0,n);}return out.toByteArray();
        }
    }
'''+marker,1)
p.write_text(s)
p=Path("launcher/app/build.gradle");s=p.read_text();s,n=re.subn(r"versionCode\s+25\b","versionCode 26",s,count=1);assert n==1;s,n=re.subn(r"versionName\s+'3\.7\.0'","versionName '3.7.1'",s,count=1);assert n==1;p.write_text(s)
print("PASS: responsive protected-manager logo display, Subuh catalogue, foreground video loop watchdog, Launcher 3.7.1")
