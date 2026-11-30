from pathlib import Path
import re, subprocess, tempfile
J=Path("launcher/app/src/main/java/com/gathin/tvhome")
p=J/"ThemeFiles.java";s=p.read_text()
anchor='        if (segments.size() == 2 && "pbs-wallpapers".equals(segments.get(0))) {'
assert s.count(anchor)==1
s=s.replace(anchor,'''        if (segments.size() == 2 && "pbs-brand".equals(segments.get(0))) {
            String name = segments.get(1);
            if ("pbs-brand-logo.png".equals(name) || "pbs-brand-logo.json".equals(name)) {
                return "pbs-brand/" + name;
            }
            return null;
        }
'''+anchor,1)
p.write_text(s)
# Regression-test the actual provider path resolver, including prohibited paths.
with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp)
    (t/"ThemeFiles.java").write_text(s)
    (t/"Config.java").write_text('package com.gathin.tvhome; class Config {static final String FILE_NAME="config.json";}')
    (t/"WallpaperCaptions.java").write_text('package com.gathin.tvhome; class WallpaperCaptions {static final String FILE_NAME="captions.txt";}')
    (t/"BrandPathTest.java").write_text(r'''package com.gathin.tvhome;
import java.util.Arrays;
public class BrandPathTest {
    static void test(String expected,String... parts){
        String actual=ThemeFiles.path(Arrays.asList(parts));
        if(!java.util.Objects.equals(expected,actual))throw new AssertionError(Arrays.toString(parts)+": "+actual);
    }
    public static void main(String[] args){
        test("pbs-brand/pbs-brand-logo.png","pbs-brand","pbs-brand-logo.png");
        test("pbs-brand/pbs-brand-logo.json","pbs-brand","pbs-brand-logo.json");
        test("pbs-brand-logo.png","pbs-brand-logo.png");
        test("adzan_subuh.mp3","adzan_subuh.mp3");
        test("pbs-wallpapers/test.mp4","pbs-wallpapers","test.mp4");
        test(null,"pbs-brand","../config.json");
        test(null,"pbs-brand","other.png");
        test(null,"pbs-brand","nested","pbs-brand-logo.png");
        System.out.println("PASS: actual ThemeFiles brand URI regression tests");
    }
}''')
    subprocess.run(["javac","-d",tmp,*map(str,t.glob("*.java"))],check=True)
    subprocess.run(["java","-cp",tmp,"com.gathin.tvhome.BrandPathTest"],check=True)
p=J/"PbsBrandLogo.java";s=p.read_text()
old='File image=new File(dir,"pbs-brand-logo.png"), cfg=new File(dir,"pbs-brand-logo.json");'
new='''File brand=new File(dir,"pbs-brand");
                            File image=new File(brand,"pbs-brand-logo.png"), cfg=new File(brand,"pbs-brand-logo.json");
                            // Preserve branding from v1.0.16 until new settings arrive.
                            if(!cfg.isFile())cfg=new File(dir,"pbs-brand-logo.json");
                            if(!image.isFile())image=new File(dir,"pbs-brand-logo.png");'''
assert s.count(old)==1;s=s.replace(old,new,1)
# Reattempt reading a transient/partial write rather than caching it permanently.
s=s.replace('stamp[0]=revision; enabled[0]=false;', 'enabled[0]=false;')
anchor='                            int desired=(int)(44*dp*scale[0]/100f);'
assert s.count(anchor)==1
s=s.replace(anchor,anchor,1)
old='''                                }
                            }
                            int desired='''
new='''                                }
                                stamp[0]=revision;
                            }
                            int desired='''
assert s.count(old)==1;s=s.replace(old,new,1)
p.write_text(s)
p=Path("launcher/app/build.gradle");s=p.read_text();s,n=re.subn(r"versionCode\s+26\b","versionCode 27",s,count=1);assert n==1;s,n=re.subn(r"versionName\s+'3\.7\.1'","versionName '3.7.2'",s,count=1);assert n==1;p.write_text(s)
print("PASS: dedicated allow-listed logo directory; legacy logo preserved; Launcher 3.7.2")
