# PBS CleanYourTV v1.0.13

Cumulative release built on the v1.0.12 pipeline.

## Manager 1.0.13 (versionCode 43)
- Accept current Google AI Studio API key syntax including AQ.* and legacy AIza* keys.
- Validate Gemini credentials against the Google Generative Language models endpoint using x-goog-api-key.
- Preserve encrypted Android Keystore storage and Manager-to-TV settings sync.
- Request foreground phone location permission on first launch after install/update; Android still requires the user to approve the system permission dialog.
- Automatically obtain a current phone location (GPS/network provider) when the prayer settings are opened and permission is available; provide a manual GPS refresh button.
- Reverse-geocode the coordinates to a location label where Android Geocoder is available.
- Add an online adzan audio catalogue backed by Wikimedia Commons.
- Filter audio by supported MIME type, file size, and reusable CC/CC0/public-domain metadata.
- Preview audio before selecting; download and sync to the TV using the existing verified ThemeProvider path.
- Transfer a source/license receipt beside each selected audio file.

## Embedded Launcher 3.7.0 (versionCode 25)
- Accept AQ.* Gemini keys in the launcher's own Gemini setup and Manager settings receiver.
- Accept Manager-supplied adzan source/license receipt files through the allow-listed ThemeProvider.

## Compatibility and safety
- Existing v1.0.12 wallpaper, live-wallpaper, football, prayer, adzan reminder, encrypted-key, and ADB synchronization features remain in the cumulative build.
- Location is foreground-only; no background-location permission is requested.
- Audio downloads are capped at 15 MB and copied unchanged.
- Wikimedia Commons license and author/source metadata are shown in Manager and saved to the TV.
