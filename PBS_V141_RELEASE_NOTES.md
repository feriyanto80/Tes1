# PBS CleanYourTV v1.0.41 — CCTV Credential Bridge & Netflix Full-Cover Artwork

Cumulative parent: PBS CleanYourTV v1.0.40, commit d72b8d2d03637e63cd67526c926b78e8d8542259.

## Fixes
- Manager CCTV viewer credentials are persisted locally with a non-exportable Android Keystore AES-GCM key.
- Manager can restore its viewer login from the encrypted vault.
- The existing authenticated ADB Manager-to-TV settings sync now carries the saved viewer credentials without a manual CCTV pairing code.
- The TV imports the credentials into its own Android Keystore AES-GCM vault. The temporary Manager settings payload is deleted immediately after reading; no plaintext credential is retained in TV preferences or logs.
- TV in-memory CCTV sessions are invalidated when new Manager credentials arrive, then the widget silently authenticates with the saved viewer account.
- Netflix artwork uses full-card CENTER_CROP, removes the round sports-badge placeholder, uses official Netflix image hosts with browser headers, and permits image downloads up to 4 MB.

## Preserved
- Manager package id.pbsgroup.cleanyourtv.manager, version 1.0.41/versionCode 71.
- Launcher package com.gathin.tvhome, version 3.9.6/versionCode 51.
- Existing v1.0.40 cumulative source, widget arrangement, permanent release signing, and integrity checks.
- No manual CCTV pairing code.
- Existing HLS stream path and server ACL checks. Yoosee P2P remains capability-gated and is not represented as operational by this release.

## Security and runtime notes
Manager credentials are encrypted at rest on the phone and re-encrypted under the TV's own Android Keystore after authenticated ADB transfer. The transfer payload is short-lived and deleted before parsing. HLS playback still requires an enabled camera, a selected Camera ID, and server-side preview permission. If Auto Preview is disabled, the widget will authenticate automatically and wait for OK/tap to start playback.
