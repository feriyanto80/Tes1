from pathlib import Path
j=Path('launcher/app/src/main/java/com/gathin/tvhome')
p=j/'PbsCctv.java'
s=p.read_text()
def edit(old,new):
    global s
    assert s.count(old)==1,(old[:120],s.count(old))
    s=s.replace(old,new,1)
edit('Login PBS CCTV • OK','Belum login • OK untuk pengaturan')
edit('Pilih kamera • OK','Belum pilih kamera • OK')
edit('    private static void error(Activity a,String message)', '''    private static String diagnosis(Exception e){
        if(e instanceof ApiError)return "HTTP "+((ApiError)e).status;
        if(e instanceof javax.net.ssl.SSLException)return "TLS_GAGAL";
        if(e instanceof java.net.SocketTimeoutException)return "TIMEOUT";
        if(e instanceof java.net.UnknownHostException)return "DNS_GAGAL";
        if(e instanceof org.json.JSONException)return "RESPONS_JSON_TIDAK_VALID";
        if(e instanceof IllegalStateException)return "SESSION_FORMAT_TIDAK_VALID";
        if(e instanceof java.io.IOException)return "JARINGAN_GAGAL";
        return "RESPONS_TIDAK_VALID";
    }
    private static void error(Activity a,String message)''')
edit('try{Reply r=request("/api/login"', 'String stage="LOGIN";try{Reply r=request("/api/login"')
edit('session=s;registry(s);MAIN.post','session=s;stage="REGISTRY";registry(s);MAIN.post')
edit('catch(Exception e){MAIN.post(()->error(a,"Login atau sinkronisasi gagal. Periksa akun, jaringan dan izin kamera."));}', 'catch(Exception e){if("LOGIN".equals(stage)||(e instanceof ApiError&&((ApiError)e).status==401))session=null;String detail=stage+": "+diagnosis(e);MAIN.post(()->error(a,detail));}')
edit('MAIN.post(()->error(a,"Daftar kamera gagal. Login ulang bila sesi berakhir."));','MAIN.post(()->error(a,"REGISTRY: "+diagnosis(e)));')
p.write_text(s)
p=Path('launcher/app/build.gradle')
s=p.read_text()
assert s.count('versionCode 47')==1 and s.count("versionName '3.9.2'")==1
p.write_text(s.replace('versionCode 47','versionCode 48').replace("versionName '3.9.2'","versionName '3.9.3'"))
print('PBS v138 Launcher diagnostic states applied; no authentication or P2P gate bypass.')
