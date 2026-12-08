# PBS CleanYourTV v1.0.37 — Dual CCTV Engine & Smart Camera Widget

**Status: source integration preview, not a compiled APK or completed dual-engine release.**

Pinned cumulative baseline: `feriyanto80/Tes1`, branch `pbs-cleanyourtv-allinone-v136`, commit `7bc0a4c7b3af31c19615badb9b5f15ed5737e665` (successful Actions run `47995066724`). This package is a source delta plus deterministic baseline retrieval; it does not contain the complete upstream trees or private signing material. Previous patch scripts, upstream/donor commits, Manager ID, Launcher ID, embedded APK, logo checks and existing signing gates are preserved by the existing workflow. New Manager versionCode 67, Launcher versionCode 47 / 3.9.2.

## Implemented in source (uncompiled)
- A seventh standard card in the existing 1–5 widgets-per-row arrangement, no header or logo changes.
- Manager: ON/OFF, HLS/P2P/Auto selection, SD/HD, optional PBS camera ID, auto-preview, reconnect. Settings sent over the existing Manager-to-TV path; existing nonsecret read-back verifies all except the optional camera ID. Selecting the camera on TV does not automatically pull it into Manager.
- Launcher: local viewer login, camera registry from `/api/state` (enabled cameras only, server ACL still authoritative), HLS preview, fullscreen, muted playback and explicit session logout. Password/session are not persisted or sent by Manager; process death requires login again. Use a dedicated non-admin viewer.
- AndroidX Media3 HLS; bounded wait for stream readiness, scoped cookie, no redirects, exact HTTPS host and lease-specific manifest/segment paths, stop request on widget disable/navigation/replacement/shutdown. Stop delivery is best effort; lease expires server-side after idle. Auto preview off by default; automatic requests use `auto:true` so PBS CCTV's server autoplay restrictions still apply.
- P2P selection is a capability gate, **not a functioning Android P2P engine**. Explicit P2P displays an unavailable state. Auto selects HLS because the Android P2P provider is absent. No raw Yoosee account tokens, GWell secrets, or vendor password export. A supported Android SDK or a licensed, tested Android port and scoped device authorization are required.

## Build preparation
1. Extract this ZIP in a trusted development environment with Git and Python 3. Use `bash prepare.sh` from the extracted folder. It fetches the pinned baseline and creates a NEW local branch with the patch staged. No push or change to GitHub is automatic. A new target directory is mandatory. The public repository must be reachable.
2. Review staged changes (`git -C PBS-CleanYourTV-v137-build diff --cached`). Commit and push the new branch with your existing authenticated Git account:
   ```bash
   cd PBS-CleanYourTV-v137-build
   git commit -m "PBS CleanYourTV v1.0.37 CCTV integration preview"
   git push -u origin pbs-cleanyourtv-allinone-v137
   ```
3. Existing GitHub Actions signing-ready variable and secrets must remain configured. Do not generate or replace the signing key. Check the Actions run and artifact, and only install after build success, certificate verification and runtime validation. There is no APK in this ZIP.
4. Configure a dedicated PBS CCTV local viewer with appropriate camera grants; in TV Launcher Settings enable CCTV, login, select camera and choose HLS, then click the card. Manager can sync settings. Do not use an administrator account or share passwords in source/ADB payloads.

## Verified backend contract (uploaded v0.0.20.3)
| Route | Contract |
|---|---|
| POST `/api/login` | `{username,password}`; response `csrf` and `pbs_session` cookie; 8 hours |
| GET `/api/state` | `cameras`: `id`, `name`, `site`, `enabled`; server ACL |
| POST `/api/stream` | `{id,quality,preview,auto}`; response `{id,url,quality,shared}`; `id` is lease, not camera ID |
| GET `/api/stream/status?id=<lease>` | `ready`, `terminal`, etc.; poll readiness before player |
| GET `/media/<lease>/index.m3u8` | protected manifest; segment route `s#########.ts` |
| POST `/api/stop` | `{id:<lease>,reason}`; CSRF and cookie required |
| POST `/api/logout` | revoke session; CSRF and cookie required |

POST after login uses `x-csrf-token`. Both camera ID and lease are 64 lowercase hexadecimal characters. Do not substitute a Yoosee device ID for the PBS Camera ID. `/api/state` intentionally excludes device secrets and raw vendor credentials. No server changes are included.

## Validation status and release gates
- Python patch syntax and shell syntax tested. Backend route contract checked against uploaded source. Existing baseline GitHub Actions success verified.
- Full patch anchor application, Gradle resolution, compilation, APK signing and runtime tests **not performed** in the current environment (no GitHub network access from container). The patch fails closed on mismatched anchors. Do not deploy directly to production TV.
- Test login valid/invalid and session expiry; disabled/ungranted camera 403; autoplay server refusal; 1–5 cards-per-row; TV background; disable during opening; stop lease; fullscreen; stale stream; H.264/H.265 on real TV; update over current APK with unchanged signing; Manager setting sync. P2P requires separate development and live validation before declaring the requested dual engine complete.
