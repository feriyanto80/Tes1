#!/usr/bin/env node
// Local operator only. No credentials, raw errors, or configuration values are printed.
import fs from 'node:fs';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
const root=path.resolve(process.argv[2]||path.join(process.env.HOME||'.','pbs-cctv'));
const keys=['app_id','iot_video_app_id','app_token'];
const expected='9a4a3ade400c21a33e1bc80b0b922cc4091e626d';
const vendor=path.join(root,'vendor','ha-yoosee');
let ready=true;
console.log('PBS CCTV v144 P2P READINESS — LOCAL READ ONLY');
try {
 const pkg=JSON.parse(fs.readFileSync(path.join(root,'package.json'),'utf8'));
 const valid=pkg.name==='pbs-cctv-cloud-viewer'&&pkg.version==='0.0.20.5';
 console.log('EXPECTED_BACKEND:',valid?'PASS':'VERSION_MISMATCH');
 if(!valid)process.exit(2);
} catch {console.log('BACKEND_UNAVAILABLE');process.exit(2);}
const git=spawnSync('git',['-C',vendor,'rev-parse','HEAD'],{encoding:'utf8',timeout:10000,stdio:['ignore','pipe','ignore']});
const pinned=git.status===0&&git.stdout.trim()===expected;
console.log('UPSTREAM_PIN:',pinned?'MATCH':'NOT_VERIFIED');
if(!pinned)ready=false;
try {
 const obj=JSON.parse(fs.readFileSync(path.join(vendor,'custom_components','yoosee_cloud','app_keys.json'),'utf8'));
 for(const k of keys){const ok=typeof obj[k]==='string'&&obj[k].trim().length>0;console.log(k.toUpperCase()+':',ok?'PRESENT':'MISSING');if(!ok)ready=false;}
} catch {console.log('APP_KEYS: UNAVAILABLE_OR_INVALID');ready=false;}
console.log('STATIC_READINESS:',ready?'PASS':'INCOMPLETE');
console.log('TOKEN_SCOPE: ACCOUNT_LEVEL_NOT_PROVEN_CAMERA_SCOPED');
console.log('ANDROID_SDK: NOT_VERIFIED');
console.log('P2P_PLAYBACK: NOT_TESTED');
if(process.argv.includes('--cache-audit')){
 const r=spawnSync(process.execPath,['--v8-pool-size=1','diagnose-p2p-cache.mjs'],{cwd:root,timeout:180000,stdio:'inherit'});
 console.log('EXISTING_CACHE_AUDIT:',r.status===0?'COMPLETED':'INCOMPLETE');
 if(r.status!==0)ready=false;
}
process.exitCode=ready?0:1;
