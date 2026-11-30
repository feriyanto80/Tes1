from pathlib import Path
import re,base64,hashlib
J=Path("launcher/app/src/main/java/com/gathin/tvhome")
asset=base64.b64decode((Path("../scripts/pbs-v118-default-brand.webp.b64")).read_text().strip(),validate=True)
assert hashlib.sha256(asset).hexdigest()=="6d914ae10af227a6fe6a4f51cf807040fb7816988818743dab5bc88c959c759c"
dst=Path("launcher/app/src/main/assets/pbs-default-brand.webp");dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(asset)

(J/"PbsBrandLogo.java").write_text(r'''package com.gathin.tvhome;

import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Typeface;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.RelativeLayout;
import android.widget.TextView;
import java.io.File;
import java.io.InputStream;
import org.json.JSONObject;

final class PbsBrandLogo {
    private static final String COMPANY="PT. PANCA BASWARA SAKTI";
    static void install(Activity a, View settings) {
        View buttons=a.findViewById(R.id.topButtons);
        View left=a.findViewById(R.id.leftBlock);
        if(settings==null||buttons==null||!(buttons.getParent() instanceof RelativeLayout)) return;
        RelativeLayout header=(RelativeLayout)buttons.getParent();
        float dp=a.getResources().getDisplayMetrics().density;
        LinearLayout row=new LinearLayout(a);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.END|Gravity.CENTER_VERTICAL);
        row.setFocusable(false);row.setClickable(false);
        row.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        TextView title=new TextView(a);
        title.setSingleLine(true);title.setEllipsize(TextUtils.TruncateAt.END);
        title.setTextColor(0xFFFFFFFF);title.setTypeface(Typeface.DEFAULT,Typeface.BOLD);
        title.setIncludeFontPadding(false);title.setGravity(Gravity.END|Gravity.CENTER_VERTICAL);
        title.setShadowLayer(3*dp,0,dp,0xAA000000);
        ImageView logo=new ImageView(a);
        logo.setScaleType(ImageView.ScaleType.FIT_END);
        logo.setFocusable(false);
        LinearLayout.LayoutParams tp=new LinearLayout.LayoutParams(0,-1,1f);
        tp.setMarginEnd(Math.round(8*dp));
        row.addView(title,tp);
        row.addView(logo,new LinearLayout.LayoutParams(1,1));
        RelativeLayout.LayoutParams lp=new RelativeLayout.LayoutParams(1,1);
        lp.addRule(RelativeLayout.ALIGN_PARENT_TOP);
        lp.addRule(RelativeLayout.ALIGN_PARENT_END);
        header.addView(row,lp);
        row.setVisibility(View.GONE);
        Bitmap defaultLogo=null;
        try(InputStream in=a.getAssets().open("pbs-default-brand.webp")){
            defaultLogo=BitmapFactory.decodeStream(in);
        }catch(Exception ignored){}
        final Bitmap bundled=defaultLogo;
        final int originalMin=left==null?0:left.getMinimumHeight();
        final long[] last={Long.MIN_VALUE};
        final int[] logoScale={100},textScale={100},appliedSp={-1};
        final boolean[] enabled={true};
        final Bitmap[] chosen={bundled};
        final Runnable refresh=new Runnable(){
            @Override public void run(){
                if(a.isDestroyed()||a.isFinishing()||!header.isAttachedToWindow())return;
                try {
                    File dir=Config.dir(a);
                    File brand=dir==null?null:new File(dir,"pbs-brand");
                    File cfg=brand==null?null:new File(brand,"pbs-brand-logo.json");
                    File image=brand==null?null:new File(brand,"pbs-brand-logo.png");
                    if(dir!=null && !cfg.isFile()) cfg=new File(dir,"pbs-brand-logo.json");
                    if(dir!=null && !image.isFile()) image=new File(dir,"pbs-brand-logo.png");
                    long revision=(cfg==null?0:cfg.lastModified()*31+cfg.length())+
                        (image==null?0:image.lastModified()*17+image.length());
                    if(last[0]!=revision){
                        JSONObject json=new JSONObject();
                        if(cfg!=null&&cfg.isFile()&&cfg.length()<4096)
                            json=new JSONObject(new String(java.nio.file.Files.readAllBytes(cfg.toPath()),java.nio.charset.StandardCharsets.UTF_8));
                        Bitmap b=bundled;
                        if(!json.optBoolean("useDefault",false)&&image!=null&&image.isFile()&&image.length()<=2097152){
                            BitmapFactory.Options opt=new BitmapFactory.Options();
                            opt.inJustDecodeBounds=true;BitmapFactory.decodeFile(image.getPath(),opt);
                            if(opt.outWidth>0&&opt.outHeight>0&&opt.outWidth<=2048&&opt.outHeight<=2048){
                                Bitmap custom=BitmapFactory.decodeFile(image.getPath());
                                if(custom!=null)b=custom;
                            }
                        }
                        chosen[0]=b;logo.setImageBitmap(b);
                        enabled[0]=json.optBoolean("enabled",true);
                        logoScale[0]=Math.max(40,Math.min(140,json.optInt("size",100)));
                        textScale[0]=Math.max(60,Math.min(140,json.optInt("textSize",100)));
                        String name=json.optString("company",COMPANY).trim();
                        title.setText(name.length()>80?name.substring(0,80):name);
                        last[0]=revision;
                    }
                    if(!enabled[0]||chosen[0]==null){
                        row.setVisibility(View.GONE);
                        if(left!=null&&left.getMinimumHeight()!=originalMin)left.setMinimumHeight(originalMin);
                    }else{
                        int gap=Math.round(5*dp), wanted=Math.round(40*dp*logoScale[0]/100f);
                        int free=buttons.getTop()-gap;
                        if(left!=null&&free<wanted){
                            int min=Math.min(Math.round(112*dp),Math.max(originalMin,buttons.getHeight()+wanted+gap+Math.round(6*dp)));
                            if(left.getMinimumHeight()!=min)left.setMinimumHeight(min);
                        }
                        int h=Math.min(wanted,Math.max(0,free));
                        if(h>=12*dp&&header.getWidth()>0){
                            int iw=Math.min(Math.round(h*chosen[0].getWidth()/(float)chosen[0].getHeight()),Math.round(92*dp));
                            int max=Math.min(header.getWidth()*45/100,Math.max(buttons.getWidth(),Math.round(240*dp)));
                            int w=Math.max(iw+Math.round(8*dp),Math.min(max,Math.round(310*dp)));
                            android.view.ViewGroup.LayoutParams rlp=row.getLayoutParams();
                            if(rlp.width!=w||rlp.height!=h){rlp.width=w;rlp.height=h;row.setLayoutParams(rlp);}
                            android.view.ViewGroup.LayoutParams ilp=logo.getLayoutParams();
                            if(ilp.width!=iw||ilp.height!=h){ilp.width=iw;ilp.height=h;logo.setLayoutParams(ilp);}
                            float sp=Math.max(9f,Math.min(17f,12f*textScale[0]/100f));
                            if(appliedSp[0]!=Math.round(sp)){
                                appliedSp[0]=Math.round(sp);
                                if(android.os.Build.VERSION.SDK_INT>=26)title.setAutoSizeTextTypeUniformWithConfiguration(7,Math.max(8,Math.round(sp)),1,TypedValue.COMPLEX_UNIT_SP);
                                else title.setTextSize(TypedValue.COMPLEX_UNIT_SP,sp);
                            }
                            row.setVisibility(View.VISIBLE);
                        }else row.setVisibility(View.GONE);
                    }
                }catch(Exception e){
                    android.util.Log.w("PBSBrand","Brand settings unavailable; retrying",e);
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

# TextureView owns a single muted MediaPlayer. Surface destruction, completion,
# errors and a missing decoded frame have distinct recovery paths.
(J/"PbsLoopVideoView.java").write_text(r'''package com.gathin.tvhome;
import android.content.Context;
import android.graphics.Matrix;
import android.graphics.SurfaceTexture;
import android.media.MediaPlayer;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.Surface;
import android.view.TextureView;
import java.io.File;

final class PbsLoopVideoView extends TextureView implements TextureView.SurfaceTextureListener {
    private final Handler handler=new Handler(Looper.getMainLooper());
    private MediaPlayer player;
    private File selected;
    private boolean wanted,prepared,closed,retryPending;
    private long openedAt,lastFrame,startedAt,lastTimestamp=Long.MIN_VALUE;
    private int failures,videoWidth,videoHeight;
    private static final String TAG="PBS.LiveWallpaper";
    private final Runnable retry=()->{retryPending=false;open();};
    private final Runnable watchdog=new Runnable(){
        @Override public void run(){
            if(closed||!wanted||selected==null||!isAvailable())return;
            long now=SystemClock.elapsedRealtime();
            if(player==null){
                if(!retryPending)scheduleRetry("player missing");
            }else if(!prepared){
                if(now-openedAt>12000)scheduleRetry("prepare timeout");
            }else if(now-Math.max(lastFrame,startedAt)>5000){
                scheduleRetry("no decoded frame for 5s");
            }
            if(wanted&&!closed&&isAvailable())handler.postDelayed(this,1000);
        }
    };
    PbsLoopVideoView(Context context){
        super(context);
        setSurfaceTextureListener(this);
        setFocusable(false);setFocusableInTouchMode(false);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
    }
    void select(File file){
        if(closed)return;
        if(file.equals(selected)){
            if(wanted&&player==null&&!retryPending)open();
            return;
        }
        selected=file;failures=0;
        handler.removeCallbacks(retry);retryPending=false;release();
        if(wanted)open();
    }
    void resumePlayback(){
        if(closed)return;
        wanted=true;
        handler.removeCallbacks(watchdog);
        if(selected!=null&&isAvailable()){
            if(player==null&&!retryPending)open();
            else if(prepared&&player!=null)play(player);
            handler.postDelayed(watchdog,1000);
        }
    }
    void suspendPlayback(){
        wanted=false;
        handler.removeCallbacks(retry);retryPending=false;handler.removeCallbacks(watchdog);
        release(); // free decoder for Netflix etc.; retain the selected file.
    }
    void clear(){
        suspendPlayback();selected=null;failures=0;
    }
    void dispose(){
        closed=true;clear();
        setSurfaceTextureListener(null);
    }
    private void open(){
        if(closed||!wanted||selected==null||!isAvailable()||!selected.isFile())return;
        handler.removeCallbacks(retry);retryPending=false;release();
        SurfaceTexture texture=getSurfaceTexture();
        if(texture==null)return;
        MediaPlayer mp;
        try{mp=new MediaPlayer();}catch(RuntimeException e){scheduleRetry("create player");return;}
        player=mp;openedAt=SystemClock.elapsedRealtime();lastFrame=0;
        lastTimestamp=Long.MIN_VALUE;
        try{
            mp.setDataSource(selected.getAbsolutePath());
            Surface surface=new Surface(texture);
            try{mp.setSurface(surface);}finally{surface.release();}
            mp.setOnVideoSizeChangedListener((p,w,h)->{
                if(player!=p)return;
                videoWidth=w;videoHeight=h;transform();
            });
            mp.setOnPreparedListener(p->{
                if(player!=p||!wanted||closed)return;
                prepared=true;
                try{
                    p.setLooping(true);p.setVolume(0f,0f);
                    videoWidth=p.getVideoWidth();videoHeight=p.getVideoHeight();
                    transform();play(p);
                }catch(RuntimeException e){scheduleRetry("prepare/start: "+e.getClass().getSimpleName());}
            });
            mp.setOnCompletionListener(p->{
                if(player!=p||!wanted||closed)return;
                // Native looping normally suppresses completion. OEM fallback: restart now.
                try{p.seekTo(0);p.start();startedAt=SystemClock.elapsedRealtime();}
                catch(RuntimeException e){scheduleRetry("completion restart");}
            });
            mp.setOnErrorListener((p,w,x)->{
                if(player==p)scheduleRetry("decoder "+w+"/"+x);
                return true;
            });
            mp.prepareAsync();
        }catch(Exception e){scheduleRetry("open: "+e.getClass().getSimpleName());}
    }
    private void play(MediaPlayer mp){
        if(player!=mp||!wanted||!prepared)return;
        try{
            mp.setLooping(true);
            if(!mp.isPlaying())mp.start();
            startedAt=SystemClock.elapsedRealtime();
        }catch(RuntimeException e){scheduleRetry("resume");}
    }
    private void scheduleRetry(String reason){
        if(closed||!wanted||selected==null)return;
        if(retryPending)return;
        release();
        long delay=Math.min(8000L,500L << Math.min(failures++,4));
        Log.w(TAG,reason+"; retry in "+delay+" ms");
        retryPending=true;handler.postDelayed(retry,delay);
    }
    private void release(){
        MediaPlayer old=player;player=null;prepared=false;
        if(old!=null){
            try{old.setOnPreparedListener(null);old.setOnErrorListener(null);old.setOnCompletionListener(null);old.release();}
            catch(RuntimeException ignored){}
        }
    }
    private void transform(){
        int w=getWidth(),h=getHeight();
        if(w<=0||h<=0||videoWidth<=0||videoHeight<=0)return;
        float factor=Math.max(w/(float)videoWidth,h/(float)videoHeight);
        Matrix m=new Matrix();
        m.setScale(videoWidth*factor/w,videoHeight*factor/h,w/2f,h/2f);
        setTransform(m);
    }
    @Override public void onSurfaceTextureAvailable(SurfaceTexture s,int w,int h){
        if(wanted&&!closed){open();handler.removeCallbacks(watchdog);handler.postDelayed(watchdog,1000);}
    }
    @Override public void onSurfaceTextureSizeChanged(SurfaceTexture s,int w,int h){transform();}
    @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture s){
        handler.removeCallbacks(retry);retryPending=false;handler.removeCallbacks(watchdog);release();return true;
    }
    @Override public void onSurfaceTextureUpdated(SurfaceTexture s){
        long timestamp=s.getTimestamp();
        if(timestamp!=lastTimestamp){lastTimestamp=timestamp;lastFrame=SystemClock.elapsedRealtime();failures=0;}
    }
}
''')
# Apply to the actual cumulative renderer. Preserve all still-image behavior.
p=J/"WallpaperPlayer.java";s=p.read_text()
def rep(old,new):
    global s
    assert s.count(old)==1,(old[:120],s.count(old))
    s=s.replace(old,new,1)
def replace_method(signature,new):
    global s
    start=s.index(signature);brace=s.index("{",start);depth=1;i=brace+1
    while depth and i<len(s):
        if s[i]=="{":depth+=1
        elif s[i]=="}":depth-=1
        i+=1
    assert depth==0
    s=s[:start]+new+s[i:]
rep("    private final VideoView video;","    private final PbsLoopVideoView video;")
a=s.index("    private boolean videoPrepared;");b=s.index("    private final int backgroundColor;",a)
s=s[:a]+s[b:]
a=s.index("        video = new VideoView(context);");b=s.index("        names = config.wallpaperCaptions",a)
s=s[:a]+'''        video = new PbsLoopVideoView(context);
        video.setVisibility(View.GONE);
'''+s[b:]
replace_method("    void start()","""    void start() {
        active = true;
        if (videoFile != null) video.resumePlayback();
        update();
    }""")
replace_method("    void stop()","""    void stop() {
        active = false;
        video.suspendPlayback();
    }""")
replace_method("    void close()","""    void close() {
        active = false;
        closed = true;
        video.dispose();
        videoFile = null;
        decoder.shutdownNow();
    }""")
rep("""        if (video.isPlaying()) video.stopPlayback();
        videoPrepared = false;
        videoFile = null;
        video.setVisibility(View.GONE);""","""        video.suspendPlayback();""")
# Do not clear the selection on memory pressure or change video into a still.
rep("""        if (videoFile != null || videoPrepared) {
            try { video.stopPlayback(); } catch (RuntimeException ignored) {}
            videoPrepared = false;
            videoFile = null;
            video.setVisibility(View.GONE);
        }""","""        if (videoFile != null) {
            video.clear();
            videoFile = null;
            video.setVisibility(View.GONE);
        }""")
replace_method("    private void showVideo(File file)","""    private void showVideo(File file) {
        if (file == null || !file.isFile()) return;
        if (current != null) {
            Bitmap old=current;current=null;image.setImageDrawable(null);
            image.postDelayed(old::recycle,500);
        }
        image.setVisibility(View.GONE);
        video.setVisibility(View.VISIBLE);
        root.setBackground(null);
        videoFile=file;
        video.select(file);
        if(active)video.resumePlayback();
    }""")
# Crucial: a chosen video never waits for the photo-rotation timer to restart.
rep("        if (videoFile!=null && videoFile.isFile() && video.getVisibility()==View.VISIBLE) return;","        if (videoFile!=null && videoFile.isFile()) return;")
assert "videoPrepared" not in s and "pbsLoopGuard" not in s
p.write_text(s)
p=Path("launcher/app/build.gradle");s=p.read_text()
s,n=re.subn(r"versionCode\s+27\b","versionCode 28",s,count=1);assert n==1
s,n=re.subn(r"versionName\s+'3\.7\.2'","versionName '3.7.3'",s,count=1);assert n==1
p.write_text(s)
print("PASS: verified embedded PBS logo; right-aligned responsive branding; frame-aware local infinite playback; Launcher 3.7.3")
