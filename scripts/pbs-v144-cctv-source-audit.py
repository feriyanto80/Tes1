#!/usr/bin/env python3
"""PBS CCTV source contract audit. Read-only; never prints credential values."""
import argparse, collections, io, json, pathlib, re, zipfile

FIELDS = {
    "AppID": r"\b(?:app[_-]?id|gwell_app_id|yoosee_app_id)\b",
    "AppToken": r"\b(?:app[_-]?token|gwell_app_token|yoosee_app_token)\b",
    "AccessID": r"\b(?:access[_-]?id|iotvideo_accessid)\b",
    "AccessToken": r"\b(?:access[_-]?token|iotvideo_accesstoken)\b",
    "Camera mapping": r"\b(?:device[_-]?id|camera[_-]?id|device[_-]?family)\b",
    "Authorization": r"\b(?:acl|csrf|authorize|authorization|permission|viewer)\b",
    "Session lifecycle": r"\b(?:expires[_-]?in|expires[_-]?at|refresh[_-]?token|register|unregister)\b",
}
PATTERNS = {k: re.compile(v, re.I) for k,v in FIELDS.items()}
SUFFIXES = {".js",".mjs",".cjs",".ts",".py",".sh",".java",".kt",".json",".yaml",".yml",".toml",".ini",".md",".xml",".properties",".gradle"}
MAX = 4 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024
MAX_FILES = 8000

def clean_name(s):
    return str(s).replace("\n","?").replace("\r","?")[:240]

def allowed(name):
    p=pathlib.PurePosixPath(name)
    return not any(x in {"node_modules",".git","vendor","__pycache__"} for x in p.parts) and (p.suffix.lower() in SUFFIXES or p.name.startswith(".env"))

def scan(source):
    report=collections.defaultdict(list)
    sdk=[]
    skipped=0
    consumed=0
    files=0
    def examine(name,data):
        nonlocal consumed,files,skipped
        consumed+=len(data)
        files+=1
        if len(data)>MAX: skipped+=1;return
        text=data.decode("utf-8",errors="replace")
        for key,pat in PATTERNS.items():
            hits=[i+1 for i,line in enumerate(text.splitlines()) if pat.search(line)]
            if hits:report[key].append({"file":clean_name(name),"line_numbers":hits[:60],"matches":len(hits)})
    def check_aar(name,data):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as a:
                names=a.namelist()
                sdk.append({"file":clean_name(name),"classes_jar": "classes.jar" in names,
                  "abis":sorted({n.split("/")[1] for n in names if n.startswith("jni/") and n.endswith(".so") and len(n.split("/"))>=3})})
        except (ValueError,zipfile.BadZipFile):
            sdk.append({"file":clean_name(name),"valid_zip":False})
    if source.is_file():
        with zipfile.ZipFile(source) as z:
            for x in z.infolist():
                if files>=MAX_FILES or consumed>=MAX_TOTAL: skipped+=1;continue
                if x.is_dir():continue
                if x.filename.lower().endswith(".aar") and x.file_size<=64*1024*1024:
                    if consumed+x.file_size>MAX_TOTAL:skipped+=1;continue
                    data=z.read(x);consumed+=len(data);files+=1;check_aar(x.filename,data)
                elif allowed(x.filename):
                    if x.file_size>MAX or consumed+x.file_size>MAX_TOTAL: skipped+=1;continue
                    examine(x.filename,z.read(x))
    elif source.is_dir():
        for p in source.rglob("*"):
            if files>=MAX_FILES or consumed>=MAX_TOTAL:skipped+=1;continue
            if not p.is_file() or p.is_symlink():continue
            name=p.relative_to(source).as_posix()
            if any(x in {"node_modules",".git","vendor","__pycache__"} for x in pathlib.PurePosixPath(name).parts):continue
            if p.suffix.lower()==".aar" and p.stat().st_size<=64*1024*1024:
                if consumed+p.stat().st_size>MAX_TOTAL:skipped+=1;continue
                data=p.read_bytes();consumed+=len(data);files+=1;check_aar(name,data)
            elif allowed(name):
                if p.stat().st_size>MAX or consumed+p.stat().st_size>MAX_TOTAL:skipped+=1;continue
                examine(name,p.read_bytes())
    else:raise FileNotFoundError("Source path is not available")
    return {"production_change":False,"credential_values_exported":False,"runtime_tested":False,"files_scanned":files,"files_skipped":skipped,
      "field_references":{k:report.get(k,[]) for k in FIELDS},"android_aar_inventory":sdk,
      "note":"References do not establish valid credentials, camera entitlement, or P2P compatibility. No nested archive traversal, database access, or cloud requests."}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=pathlib.Path,help="CCTV source ZIP or installed source directory")
    args=p.parse_args()
    print(json.dumps(scan(args.source),indent=2,ensure_ascii=False))
