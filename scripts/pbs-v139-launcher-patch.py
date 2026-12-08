from pathlib import Path
j=Path('launcher/app/src/main/java/com/gathin/tvhome')
p=j/'PbsCctv.java'
s=p.read_text()
def edit(old,new):
    global s
    assert s.count(old)==1,(old[:100],s.count(old))
    s=s.replace(old,new,1)
edit('login|logout|state|stream|stop|stream/status','login|logout|state|stream|stop|tv-pair/start|tv-pair/poll|stream/status')
edit('    private static void loginDialog(Activity a,SharedPreferences p,Runnable changed){',Path(__file__).resolve().parent.parent.joinpath('payload/PbsTvPairing.java.inc').read_text()+'\n    private static void loginDialog(Activity a,SharedPreferences p,Runnable changed){')
edit('if(session==null||!validId(p.getString(CAMERA,""))){settings(a,p,()->refresh());return;}','if(session==null){pairDialog(a,p,()->refresh());return;}if(!validId(p.getString(CAMERA,""))){settings(a,p,()->refresh());return;}')
edit('Belum login • OK untuk pengaturan','Belum terhubung • OK untuk pairing')
edit('if(i==6){Session old=session;','if(i==7){pairDialog(a,p,changed);return;}\n            if(i==6){Session old=session;')
edit('"Logout sesi CCTV"}','"Logout sesi CCTV","Pairing dengan Manager"}')
# Correct player refresh when a new session becomes available. Existing auto-preview server gate retained.
p.write_text(s)
p=Path('launcher/app/build.gradle')
s=p.read_text()
assert s.count('versionCode 48')==1 and s.count("versionName '3.9.3'")==1
p.write_text(s.replace('versionCode 48','versionCode 49').replace("versionName '3.9.3'","versionName '3.9.4'"))
print('PBS v139 TV pairing client: proof-bound, bounded, server-issued session only.')
