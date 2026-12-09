# PBS CleanYourTV v1.0.42 — Netflix Poster Recovery, Title Fit & Rounded Widget Cards

Cumulative parent: PBS CleanYourTV v1.0.41, commit 15b47a91de09c22314c2c4b17997bd681a0e8613.

## Fixes
- Preserve official Netflix Tudum Top 10 image URLs and merge them into weeklyTopTen ranking records by normalized title, with rank-order fallback only when both lists have the same size.
- Invalidate the v1.0.41 Netflix cache so stored empty poster URLs cannot suppress a fresh fetch.
- Restore the Netflix title binding beside the rank number; constrain it to one autosized, ellipsized line.
- Use Tudum artwork immediately while title-page metadata is fetched as a secondary source.
- Add og:image:secure_url and twitter:image:src metadata fallbacks and increase the title-page response budget.
- Stop advertising AVIF first to Android TV; request JPEG/PNG/WebP first and permit artwork downloads up to 8 MB.
- Hide the poster view until a real image is decoded, preventing a blank black poster block.
- Clip Netflix and CCTV content to the same rounded 20dp PBS widget-card outline.

## Preserved
- Manager package id.pbsgroup.cleanyourtv.manager, version 1.0.42/versionCode 72.
- Launcher package com.gathin.tvhome, version 3.9.7/versionCode 52.
- Full v1.0.41 CCTV credential vault and Manager-to-TV sync.
- Existing widget order, card sizing, logo/header positions, HLS playback path, permanent release signing, and integrity checks.
- No manual CCTV pairing code and no new public listener.

## Verification scope
GitHub Actions validates patch anchors, Android resource XML, source assertions, Gradle builds, permanent signing, embedded Launcher integrity, and APK artifact upload. Physical TV playback and Netflix CDN behavior still require on-device validation.
