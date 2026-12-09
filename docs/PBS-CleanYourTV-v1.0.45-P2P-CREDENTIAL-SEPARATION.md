# PBS CleanYourTV v1.0.45 — Yoosee P2P Credential Separation

## Scope

This release adds a separate Yoosee Cloud username/password path for Native P2P configuration in Manager and TV. It does not reuse the PBS CCTV local viewer credentials used by HLS.

| Identity | Purpose | Storage |
|---|---|---|
| PBS CCTV viewer username/password | HLS login and camera discovery at cctv.pbsgroup.id | Existing PbsCctvCredentialsVault / PbsCctvVault |
| Yoosee Cloud username/password | Native P2P account credentials | New YooseeP2pCredentialsVault / PbsYooseeP2pVault |

## Security behavior

- Manager encrypts the Yoosee credentials with its own Android Keystore AES-GCM key.
- Manager sends the P2P credentials only through the paired Manager-to-TV ADB settings transfer.
- The one-shot settings payload is deleted by the TV receiver immediately after it is read.
- TV re-encrypts the credentials with a separate Android Keystore AES-GCM key and a separate preference namespace.
- The P2P vault has a distinct key alias from the HLS viewer vault.
- HLS logout does not clear the Yoosee P2P account.
- Passwords are never prefilled into the Manager UI and are not written to logs.
- Clearing the P2P account clears only the P2P vault on Manager and TV.

## Runtime limitation

Native P2P playback remains capability-gated. This release does not bundle the unlicensed/unverified IoTVideo AAR, does not export account-wide AppToken/AccessToken, does not invent a camera-scoped cloud session, and does not claim native P2P playback.

The P2P capability gate may only be opened after:
1. Written SDK distribution/commercial-use authorization.
2. Verified Android SDK version, ABI, and cloud compatibility.
3. Camera-family compatibility for the selected camera.
4. A server-issued, short-lived, camera-ACL-scoped session or another explicitly authorized least-privilege authentication method.
5. Real-TV registration and first-frame proof, including nonzero video dimensions and media bytes.
6. HLS regression verification and lifecycle/logout/reconnect tests.

## Version targets

- Manager: id.pbsgroup.cleanyourtv.manager — 1.0.45 / versionCode 75.
- Embedded Launcher: com.gathin.tvhome — 3.10.0 / versionCode 55.
- HLS engine, existing widgets, PBS branding, upstream/donor pins, permanent signing identities, V1/V2 signing and integrity gates remain required.
