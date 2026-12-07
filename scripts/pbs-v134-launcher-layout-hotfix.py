from pathlib import Path
import re

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
G = Path("launcher/app/build.gradle")

def edit(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

# Header: v1.0.33 inserted the Smart Header weather line into the same date
# column that the upstream date_below_clock option moves below the clock.
# Keep that column on the right side of the divider so city/weather is beside
# the time and the date stays immediately below the city.
p = J / "MainActivity.java"
edit(p,
'''    private void moveDateBelowClock() {
        View column = (View) findViewById(R.id.date).getParent();''',
'''    private void moveDateBelowClock() {
        // PBS Smart Header owns the right-hand column: weather first, date below it.
        // Moving this column below the clock would incorrectly put the city under the time.
        if (findViewById(R.id.pbsHeaderWeather) != null) return;
        View column = (View) findViewById(R.id.date).getParent();''',
"keep PBS Smart Header beside clock")

# The Netflix card was behind the full-screen app-grid container. Its lower
# portion was therefore painted over even though its measured height was valid.
# Raise the widget overlay above the grid; grid padding already reserves its
# full measured height, so this does not cover the dock or app tiles.
p = J / "HomeWidgets.java"
edit(p,
'''        if (Math.abs(row.getY() - y) > 0.5f) row.setY(y);
    }''',
'''        if (Math.abs(row.getY() - y) > 0.5f) row.setY(y);
        // widgetRow is a root overlay; keep it above the full-screen grid layer.
        row.bringToFront();
        root.invalidate();
    }''',
"raise widget overlay above app grid")

# Give the Netflix poster, synopsis and pager a little more vertical room.
edit(p,
'''    private static final int NETFLIX_HEIGHT_DP = 156;''',
'''    private static final int NETFLIX_HEIGHT_DP = 176;''',
"expand Netflix Top 10 feature card")

# Increment only the Launcher version; package identity and signing remain pinned.
s = G.read_text()
s, n1 = re.subn(r"versionCode\\s+43\\b", "versionCode 44", s, count=1)
s, n2 = re.subn(r"versionName\\s+'3\\.8\\.8'", "versionName '3.8.9'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.34 version bump mismatch: code={n1}, name={n2}")
G.write_text(s)

main = (J / "MainActivity.java").read_text()
home = (J / "HomeWidgets.java").read_text()
checks = {
    "Smart Header date column is not moved below the clock": "if (findViewById(R.id.pbsHeaderWeather) != null) return;" in main,
    "widget row is raised above full-screen grid": "row.bringToFront();" in home and "root.invalidate();" in home,
    "Netflix panel has expanded 176dp height": "NETFLIX_HEIGHT_DP = 176" in home,
    "Launcher version is 3.8.9 / code 44": "versionCode 44" in G.read_text() and "versionName '3.8.9'" in G.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.34 launcher layout hotfix checks failed")
print("PBS CleanYourTV v1.0.34 header alignment and Netflix clipping hotfix applied.")
