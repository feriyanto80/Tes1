from pathlib import Path
import re

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
GRADLE = Path("launcher/app/build.gradle")

def edit(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

# Explicitly size the two-row Home widget container. The prior wrap_content
# layout could retain the original 140dp measured height on some TV firmwares,
# leaving the secondary row clipped even though both card views were enabled.
p = J / "HomeWidgets.java"
edit(p,
'''        row.setVisibility(primaryVisible || showWeather || showResource ? View.VISIBLE : View.GONE);''',
'''        row.setVisibility(primaryVisible || showWeather || showResource ? View.VISIBLE : View.GONE);

        // Primary row: 140dp. Secondary row: 10dp gap + 140dp cards.
        // Set the parent height explicitly so Android TV firmware does not
        // keep the original single-row measurement after a Manager sync.
        int targetHeightDp = (primaryVisible ? 140 : 0) + ((showWeather || showResource) ? 150 : 0);
        int targetHeightPx = (int) (targetHeightDp * density + 0.5f);
        android.view.ViewGroup.LayoutParams rootParams = row.getLayoutParams();
        if (rootParams != null && rootParams.height != targetHeightPx) {
            rootParams.height = targetHeightPx;
            row.setLayoutParams(rootParams);
        }
        if (row instanceof android.view.ViewGroup) {
            ((android.view.ViewGroup) row).setClipChildren(false);
            ((android.view.ViewGroup) row).setClipToPadding(false);
        }
        primaryRow.setClipChildren(false);
        primaryRow.setClipToPadding(false);
        secondaryRow.setClipChildren(false);
        secondaryRow.setClipToPadding(false);
        primaryRow.requestLayout();
        secondaryRow.requestLayout();
        row.requestLayout();
        android.util.Log.i("PBS_WIDGETS", "Home widgets: prayer=" +
                prefs.getBoolean(PREF_SHOW_PRAYER, true) + ", calendar=" +
                prefs.getBoolean(PREF_SHOW_CALENDAR, true) + ", football=" +
                prefs.getBoolean(PREF_SHOW_FOOTBALL, true) + ", weather=" + showWeather +
                ", resource=" + showResource + ", heightDp=" + targetHeightDp);''',
"force measured height for secondary widget row")

# Keep the original acknowledgement format for older Manager builds, and add
# a separate read-back file for Manager v1.0.23 to verify the actual TV values.
p = J / "PbsManagerSettings.java"
edit(p,
'''        File ack = new File(folder, ACK);
        try (FileOutputStream out = new FileOutputStream(ack, false)) {
            out.write(requestId.getBytes(StandardCharsets.UTF_8));
            out.getFD().sync();
        }''',
'''        File state = new File(folder, "pbs-manager-settings-state.txt");
        String stateText = requestId
                + "\\nshow_prayer=" + p.getBoolean(HomeWidgets.PREF_SHOW_PRAYER, true)
                + "\\nshow_calendar=" + p.getBoolean(HomeWidgets.PREF_SHOW_CALENDAR, true)
                + "\\nshow_football=" + p.getBoolean(HomeWidgets.PREF_SHOW_FOOTBALL, true)
                + "\\nshow_weather=" + p.getBoolean(HomeWidgets.PREF_SHOW_WEATHER, false)
                + "\\nshow_resource_center=" + p.getBoolean(HomeWidgets.PREF_SHOW_RESOURCE_CENTER, false)
                + "\\nweather_mode=" + p.getString(HomeWidgets.PREF_WEATHER_MODE, "commercial");
        try (FileOutputStream out = new FileOutputStream(state, false)) {
            out.write(stateText.getBytes(StandardCharsets.UTF_8));
            out.getFD().sync();
        }

        // Backward-compatible ACK: previous Manager versions still expect only requestId.
        File ack = new File(folder, ACK);
        try (FileOutputStream out = new FileOutputStream(ack, false)) {
            out.write(requestId.getBytes(StandardCharsets.UTF_8));
            out.getFD().sync();
        }''',
"write actual widget preference read-back")

p = J / "ThemeFiles.java"
edit(p,
'''                    || "pbs-manager-settings-ack.txt".equals(name))''',
'''                    || "pbs-manager-settings-ack.txt".equals(name)
                    || "pbs-manager-settings-state.txt".equals(name))''',
"allow read-only widget state acknowledgement")

p = GRADLE
s = p.read_text()
s, n1 = re.subn(r"versionCode\s+32\b", "versionCode 33", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.7\.7'", "versionName '3.7.8'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.23 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

checks = {
    "secondary row has deterministic parent height": "targetHeightDp = (primaryVisible ? 140 : 0) + ((showWeather || showResource) ? 150 : 0)" in (J / "HomeWidgets.java").read_text(),
    "secondary row forces a layout pass": "secondaryRow.requestLayout();" in (J / "HomeWidgets.java").read_text(),
    "Launcher logs all five widget states": all(x in (J / "HomeWidgets.java").read_text() for x in ("PBS_WIDGETS", "PREF_SHOW_WEATHER", "PREF_SHOW_RESOURCE_CENTER")),
    "TV writes post-commit widget state read-back": "pbs-manager-settings-state.txt" in (J / "PbsManagerSettings.java").read_text() and "show_resource_center=" in (J / "PbsManagerSettings.java").read_text(),
    "state read-back is exposed through ThemeProvider": "pbs-manager-settings-state.txt" in (J / "ThemeFiles.java").read_text(),
    "legacy ACK remains requestId-only": "out.write(requestId.getBytes(StandardCharsets.UTF_8))" in (J / "PbsManagerSettings.java").read_text(),
    "Launcher 3.7.8": "versionCode 33" in GRADLE.read_text() and "3.7.8" in GRADLE.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.23 Launcher patch checks failed")
