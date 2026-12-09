# PBS CleanYourTV v1.0.46 — Yoosee P2P Authentication & Camera Discovery

## Baseline and versions
- Manager package: `id.pbsgroup.cleanyourtv.manager`, versionName `1.0.46`, versionCode `76`.
- Embedded Launcher: `com.gathin.tvhome`, versionName `3.10.1`, versionCode `56`.
- Cumulative Android baseline: v1.0.45, retaining the pinned upstream/donor, PBS branding, widgets, HLS engine, permanent signing identities, and V1/V2 signing/integrity gates.

## Authentication flow
1. Manager first authenticates to the existing PBS CCTV local viewer session.
2. The P2P panel submits the separate Yoosee email/password and region over HTTPS to `cctv.pbsgroup.id`.
3. Backend v0.0.20.6 authenticates/discovers using the existing Yoosee engine, stores the password encrypted with AES-256-GCM and user-bound AAD, and returns a user-scoped camera list.
4. Manager keeps a device-bound encrypted convenience copy. The Yoosee password is not included in the Manager-to-TV ADB payload.
5. P2P logout deletes only the Manager P2P account link and local P2P vault. It does not log out the HLS viewer or alter HLS camera grants.

## Backend API
- `POST /api/tv/p2p/login`
- `GET /api/tv/p2p/cameras`
- `POST /api/tv/p2p/refresh`
- `POST /api/tv/p2p/logout`
- `POST /api/tv/p2p/test`

All routes require an authenticated PBS session. POST requests require the existing CSRF token. Login is rate-limited and serialized per user. Camera responses expose exact device IDs/names and bounded transport evidence only; passwords, AppTokens, AccessTokens, GWell secrets, and raw `xp2p_info` are never returned.

## Native live-preview gate
The Manager displays a per-camera `Test Live P2P` control, but it remains disabled while the native gate is closed. The adjacent readiness check returns the actual backend blocker. The current audit found:
- No verified IoTVideo metadata in the inspected device cache.
- Extended numeric IDs remain unresolved against the legacy GWell transport.
- The old GWTimes demo AAR has no declared repository license and is not bundled.
- Tencent X-P2P requires verified ProductId, DeviceName, and device-specific `sys_xp2p_info` from an authorized backend; these are not inferred from Yoosee email/password or account-wide tokens.

Native playback may only be enabled after SDK redistribution authorization, actual camera-family/ABI compatibility, camera-scoped short-lived session material, and real-device first-frame proof. No fake player, mock stream, or unverified SDK is bundled.

## Required backend update
The Manager P2P login/discovery panel requires PBS CCTV backend v0.0.20.6. If v0.0.20.5 is still deployed, the UI reports that the backend API update is required; HLS remains unchanged.
