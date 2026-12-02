from pathlib import Path
import re

brand = Path("launcher/app/src/main/java/com/gathin/tvhome/PbsBrandLogo.java")
s = brand.read_text()

old = """        LinearLayout.LayoutParams logoParams = new LinearLayout.LayoutParams(dp(a, 48), dp(a, 38));
        logoParams.setMarginEnd(dp(a, 8));
        row.addView(logo, logoParams);

        LinearLayout.LayoutParams fallbackParams = new LinearLayout.LayoutParams(dp(a, 42), dp(a, 30));
        fallbackParams.setMarginEnd(dp(a, 8));
        row.addView(fallback, fallbackParams);

        LinearLayout.LayoutParams titleParams = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(a, 42));
        row.addView(title, titleParams);"""

new = """        // Reference layout: company name first, PBS mark at the far right.
        // The 8dp start margin belongs to the mark, so the gap stays between
        // the company text and logo rather than after the logo.
        LinearLayout.LayoutParams titleParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(a, 42));
        row.addView(title, titleParams);

        LinearLayout.LayoutParams logoParams = new LinearLayout.LayoutParams(dp(a, 48), dp(a, 38));
        logoParams.setMarginStart(dp(a, 8));
        row.addView(logo, logoParams);

        LinearLayout.LayoutParams fallbackParams = new LinearLayout.LayoutParams(dp(a, 42), dp(a, 30));
        fallbackParams.setMarginStart(dp(a, 8));
        row.addView(fallback, fallbackParams);"""

if s.count(old) != 1:
    raise SystemExit(f"PBS v1.0.30 logo/text order anchor mismatch: {s.count(old)}")
s = s.replace(old, new, 1)

checks = {
    "company text is inserted before PBS logo": s.index("row.addView(title, titleParams)") < s.index("row.addView(logo, logoParams)"),
    "PBS logo is rightmost child in branding row": s.index("row.addView(logo, logoParams)") < s.index("row.addView(fallback, fallbackParams)"),
    "8dp gap is between text and logo": "logoParams.setMarginStart(dp(a, 8));" in s,
    "branding row remains right-aligned": "row.setGravity(Gravity.RIGHT | Gravity.CENTER_VERTICAL);" in s,
    "controls remain below branding row": "lp.addRule(RelativeLayout.BELOW, row.getId());" in s,
    "12dp separation remains": "int gap = dp(a, 12);" in s and "lp.topMargin = gap;" in s,
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS v1.0.30 header layout regression checks failed")

brand.write_text(s)

gradle = Path("launcher/app/build.gradle")
g = gradle.read_text()
if g.count("versionCode 39") != 1 or g.count("versionName '3.8.4'") != 1:
    raise SystemExit("Launcher v1.0.30 expected base 3.8.4 / code 39")
g = g.replace("versionCode 39", "versionCode 40", 1)
g = g.replace("versionName '3.8.4'", "versionName '3.8.5'", 1)
gradle.write_text(g)

main = Path("launcher/app/src/main/java/com/gathin/tvhome/MainActivity.java").read_text()
if "PbsBrandLogo.isVisible(buttons)" not in main:
    raise SystemExit("PBS header/control-row vertical alignment guard missing")
print("PASS: PBS CleanYourTV launcher 3.8.5 — company text LEFT, logo RIGHT, controls BELOW")
