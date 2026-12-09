# PBS CleanYourTV v1.0.44 — Native Yoosee P2P Integration & Dual CCTV Engine
Status: development/preflight only. No release APK, no working P2P claim.
Baseline v1.0.43 commit 14b800c066624e05aa56bb1d0cc38c8cd7bae4bb.

Evidence:
- Cloud Viewer v0.0.20.3 and v0.0.20.5-R2 archives located in the user's Library, but raw-byte access denied. No inspection of their source or credential values was possible.
- PBS GWell scanner branch pbs-gwell-api-capability-v1.2.6 references com.tencentcs.iotvideo.IoTVideoSdk.register(long,String), LivePlayer, IoTVideoView and prepared/status/error callbacks. A return from register is not cloud authentication or live playback.
- Archived SDK candidate GWTimes/IoTVideo-Android commit 0e8ae768843018f7d46194f715f9bd46f4a79fb6, app/libs/iotvideo-release.aar, Git blob e9f100367ab4820f7c65f93ed93d55779af38408, size 9567969. No license file seen in tree; binary and license/ABI compatibility not yet verified. Do not bundle until distribution authorization is confirmed.

Integration gates:
1. Audit actual Cloud Viewer source and deployed configuration references (never export AppToken, AccessToken or session contents). Distinguish application credentials, temporary cloud access session, camera ID and PBS viewer session.
2. Confirm vendor SDK distribution license, supported ABI and cloud API compatibility; retain HLS-only when unavailable.
3. Implement server-side session issuance using actual existing authentication and camera ACL. Do not invent a deployed API or export application-wide secrets; ensure token scope/expiry/revocation compatible with selected camera. Reject global/unscoped credentials for TV distribution.
4. Integrate native player only after gates 1–3, ensure bounded retries, lifecycle release, explicit LAN/P2P/relay status only when exposed by verified SDK, first-frame proof. Auto fallback HLS only for authorized camera. No fallback on explicit ACL denial.
5. Retain v143 HLS, encrypted viewer credential sync, all widgets, branding, signing and integrity checks. Target Manager 1.0.44/code74, Launcher 3.9.9/code54 only after implementation. Keep release workflow unchanged until gates pass.
6. Test authorized 2DKantor24: registration confirmation, device mapping, media first frame, SD/HD where supported, reconnect, expiry, logout, resource release and HLS regression on actual TV.

Read-only source diagnostic:
python3 scripts/pbs-v144-cctv-source-audit.py /path/to/PBS-CCTV-Cloud-Viewer-v0.0.20.3-Cumulative.zip
Outputs field names and matching file/line numbers, not credential values. No network, database or production changes. Diagnostic output is not proof of functioning P2P.
