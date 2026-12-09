# PBS CleanYourTV v1.0.44 — Native Yoosee P2P Integration & Dual CCTV Engine
Status: HLS-preserving, P2P capability-gated release preview. This build does NOT claim native P2P playback.

## Verified on 2026-12-09
- Server readiness diagnostic: account session LOCAL_VALID; AppID, IoTVideo AppID, AppToken, AccessID and AccessToken PRESENT. No values were exported.
- Cache audit: 26 cameras; 9 legacy GWell secret records; 17 extended IDs. 17 extended IDs exceed uint32 and current server transport marks them EXTENDED_UNRESOLVED. Do not truncate IDs.
- 2DKantor24 (device ID 38819486) is enabled and has a legacy GWell secret. This is a candidate for controlled first-frame testing, not proof of playback.
- IoTVideo Android candidate AAR: GWTimes/IoTVideo-Android commit 0e8ae768843018f7d46194f715f9bd46f4a79fb6, blob e9f100367ab4820f7c65f93ed93d55779af38408. Static audit run 48217970634 succeeded; ZIP/ELF/class inspection passed; ABIs arm64-v8a and armeabi-v7a found; required Java API classes present.
- SDK distribution license NOT VERIFIED. Cloud registration, camera-family compatibility and first video frame NOT TESTED. Existing scanner branch README explicitly requires written redistribution/commercial-use permission before production deployment.

## Release behavior
- Manager 1.0.44/versionCode 74; Launcher 3.9.9/versionCode 54.
- Retain PBS CCTV HLS as the only enabled playback engine.
- P2P selection remains a visible but closed capability gate; Auto uses HLS and does not silently claim or attempt native P2P.
- Preserve package IDs, permanent signing keys, signer pins, embedded launcher checks, PBS branding and all existing widgets.
- No AppToken, AccessToken, camera secret or account-wide cloud credential is embedded or synced to TV.

## P2P gates before native integration
1. Obtain written vendor authorization and the supported Android SDK distribution package.
2. Confirm camera-family support for legacy GWell devices; the current camera cache reports no IoTVideo metadata.
3. Implement a server-issued, camera-ACL-bound, short-lived Android session. Do not hand account-wide AccessToken/AppToken to the TV.
4. Test 2DKantor24 on a real TV: registration confirmation, prepared callback, STATE_PLAY, nonzero video dimensions and AV bytes, plus reconnect, logout and release.
5. Only after all gates pass, add native P2P and Auto fallback. Explicit ACL denial must never fallback to a different camera or identity.

The build artifact, if produced, is a capability-gated preview, not a completed native P2P release.
