#!/usr/bin/env python3
"""Static SDK candidate audit; never loads or executes native or Java SDK code."""
import argparse, hashlib, io, json, pathlib, struct, subprocess, tempfile, zipfile

PIN="e9f100367ab4820f7c65f93ed93d55779af38408"
CLASSES=[
 "com.tencentcs.iotvideo.IoTVideoSdk",
 "com.tencentcs.iotvideo.iotvideoplayer.player.LivePlayer",
 "com.tencentcs.iotvideo.iotvideoplayer.IoTVideoView",
 "com.tencentcs.iotvideo.iotvideoplayer.CallTypeEnum",
 "com.tencentcs.iotvideo.iotvideoplayer.IPreparedListener",
 "com.tencentcs.iotvideo.iotvideoplayer.IStatusListener",
 "com.tencentcs.iotvideo.iotvideoplayer.IErrorListener",
]
MACHINES={"armeabi-v7a":(1,40),"arm64-v8a":(2,183),"x86":(1,3),"x86_64":(2,62)}

def audit(path):
    data=path.read_bytes()
    actual=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
    if actual!=PIN: raise ValueError("Pinned SDK Git blob mismatch")
    report={"pinned_blob_match":True,"sha256":hashlib.sha256(data).hexdigest(),
      "bytes":len(data),"native_libraries":[],"classes":{},"signatures":{},
      "distribution_license":"NOT_VERIFIED","camera_family_compatibility":"NOT_VERIFIED",
      "cloud_registration":"NOT_TESTED","first_frame":"NOT_TESTED","release_gate":"CLOSED"}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if z.testzip() is not None: raise ValueError("AAR CRC failure")
        jar=z.read("classes.jar")
        for f in z.infolist():
            parts=f.filename.split("/")
            if len(parts)!=3 or parts[0]!="jni" or not parts[-1].endswith(".so"): continue
            with z.open(f) as h: b=h.read(20)
            if len(b)<20 or b[:4]!=b"\x7fELF" or b[5] not in (1,2):
                raise ValueError("Invalid ELF header")
            machine=struct.unpack("<H" if b[5]==1 else ">H",b[18:20])[0]
            report["native_libraries"].append({"abi":parts[1],"name":parts[2],"bytes":f.file_size,
              "elf_class":b[4],"elf_machine":machine,"abi_matches_elf":MACHINES.get(parts[1])==(b[4],machine)})
        with zipfile.ZipFile(io.BytesIO(jar)) as j:
            names=set(j.namelist())
            report["classes"]={c:c.replace(".","/")+".class" in names for c in CLASSES}
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"classes.jar"
            p.write_bytes(jar)
            for c in CLASSES:
                if not report["classes"][c]: continue
                r=subprocess.run(["javap","-public","-classpath",str(p),c],capture_output=True,text=True,timeout=20)
                report["signatures"][c]={"javap_ok":r.returncode==0,"public_api":[line.strip() for line in r.stdout.splitlines() if line.strip().startswith("public ")]}
    report["abis"]=sorted({x["abi"] for x in report["native_libraries"] if x["abi_matches_elf"]})
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("aar",type=pathlib.Path)
    args=p.parse_args()
    print(json.dumps(audit(args.aar),indent=2))
