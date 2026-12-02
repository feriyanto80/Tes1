from pathlib import Path
import re

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
LAYOUT = Path("launcher/app/src/main/res/layout/activity_main.xml")
GRADLE = Path("launcher/app/build.gradle")

def replace_once(path, old, new, label, count=1):
    text = path.read_text()
    found = text.count(old)
    if found != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {found}")
    path.write_text(text.replace(old, new, count))

# ---------------------------------------------------------------------------
# 1. Restore the stock CleanYourTV single-RecyclerView dock/app-grid layout.
#    Keep the v1.0.26 dashboard persistent, but do not split the dock into a
#    second bottom RecyclerView. The stock adapter/decorations own both rows.
# ---------------------------------------------------------------------------
layout_old = '''            <androidx.recyclerview.widget.RecyclerView
                android:id="@+id/grid"
                android:layout_width="match_parent"
                android:layout_height="match_parent"
                android:layout_marginBottom="160dp"
                android:paddingTop="10dp"
                android:paddingBottom="10dp"
                android:paddingStart="10dp"
                android:paddingEnd="10dp"
                android:clipToPadding="false"
                android:clipChildren="false"
                android:overScrollMode="never"
                android:scrollbars="none"
                android:descendantFocusability="afterDescendants" />

            <androidx.recyclerview.widget.RecyclerView
                android:id="@+id/dockGrid"
                android:layout_width="match_parent"
                android:layout_height="160dp"
                android:layout_gravity="bottom"
                android:paddingStart="10dp"
                android:paddingEnd="10dp"
                android:clipToPadding="false"
                android:clipChildren="false"
                android:overScrollMode="never"
                android:scrollbars="none"
                android:descendantFocusability="afterDescendants" />'''
layout_new = '''            <androidx.recyclerview.widget.RecyclerView
                android:id="@+id/grid"
                android:layout_width="match_parent"
                android:layout_height="match_parent"
                android:paddingTop="10dp"
                android:paddingBottom="40dp"
                android:paddingStart="10dp"
                android:paddingEnd="10dp"
                android:clipToPadding="false"
                android:clipChildren="false"
                android:overScrollMode="never"
                android:scrollbars="none"
                android:descendantFocusability="afterDescendants" />

            <!-- Kept as a hidden compatibility view; the stock dock is rendered by grid. -->
            <androidx.recyclerview.widget.RecyclerView
                android:id="@+id/dockGrid"
                android:layout_width="match_parent"
                android:layout_height="160dp"
                android:layout_gravity="bottom"
                android:visibility="gone" />'''
replace_once(LAYOUT, layout_old, layout_new, "restore stock single-grid XML and hide split dock")

# Explicitly disable the v1.0.26 split surface. The v1.0.26 mapped adapter
# remains in identity mode so all existing absolute-position callbacks remain
# safe while the original DockDecoration and dock navigation are restored.
p = J / "MainActivity.java"
replace_once(
    p,
'''        dockRow = cfg.dockRow;
        singleRow = cfg.singleRow;
        pbsFixedDock = dockRow && !singleRow;''',
'''        dockRow = cfg.dockRow;
        singleRow = cfg.singleRow;
        // PBS v1.0.27: restore upstream CleanYourTV dock/app-grid composition.
        // Dock and app tiles are again rendered by the original single RecyclerView.
        pbsFixedDock = false;''',
    "disable split fixed dock and restore original dock row")

# ---------------------------------------------------------------------------
# 2. Restore PBS branding to the upper-right header area.
#    Keep the same bundled/custom image, company label, scaling and fallback.
# ---------------------------------------------------------------------------
brand = J / "PbsBrandLogo.java"
replace_once(
    brand,
'''        // Stable placement: this row is below the clock/date block, never measured
        // against topButtons.getTop() and never clipped by the Wi-Fi/Settings pills.
        RelativeLayout.LayoutParams rowParams = new RelativeLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(a, 42));
        rowParams.addRule(RelativeLayout.ALIGN_PARENT_START);
        rowParams.addRule(RelativeLayout.BELOW, R.id.leftBlock);
        rowParams.topMargin = dp(a, 3);
        header.addView(row, rowParams);''',
'''        // PBS v1.0.27: return the company mark to the upper-right header position.
        // It sits above the input/Wi-Fi/settings controls and does not occupy the
        // clock/date column or the widget/dashboard area.
        RelativeLayout.LayoutParams rowParams = new RelativeLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(a, 42));
        rowParams.addRule(RelativeLayout.ALIGN_PARENT_END);
        rowParams.addRule(RelativeLayout.ALIGN_PARENT_TOP);
        rowParams.topMargin = dp(a, 0);
        rowParams.rightMargin = dp(a, 2);
        header.addView(row, rowParams);''',
    "move PBS logo/company row to upper-right header")

# ---------------------------------------------------------------------------
# 3. Structural regression checks.
# ---------------------------------------------------------------------------
main = p.read_text()
xml = LAYOUT.read_text()
brand_text = brand.read_text()
checks = {
    "stock single RecyclerView is used by identity mapped adapter": "pbsFixedDock = false;" in main,
    "separate dock view is hidden": 'android:id="@+id/dockGrid"' in xml and 'android:visibility="gone"' in xml,
    "stock grid has no 160dp reserved bottom margin": 'android:layout_marginBottom="160dp"' not in xml,
    "stock 40dp bottom grid padding restored": 'android:paddingBottom="40dp"' in xml,
    "stock dock decoration is active in legacy mode": "if (dockRow && !pbsFixedDock) grid.addItemDecoration" in main,
    "dashboard remains persistent": "dashboard is a persistent sibling" in (J / "HomeWidgets.java").read_text(),
    "PBS logo is upper-right aligned": "rowParams.addRule(RelativeLayout.ALIGN_PARENT_END);" in brand_text
        and "rowParams.addRule(RelativeLayout.ALIGN_PARENT_TOP);" in brand_text,
    "old below-clock logo placement removed": "rowParams.addRule(RelativeLayout.BELOW, R.id.leftBlock);" not in brand_text,
    "PBS company text and fallback retained": 'fallback.setText("PBS")' in brand_text and 'PT. PANCA BASWARA SAKTI' in brand_text,
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.27 launcher structural checks failed")

# Launcher version increment; preserve package ID and permanent signing lineage.
s = GRADLE.read_text()
s, n1 = re.subn(r"versionCode\s+36\b", "versionCode 37", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.8\.1'", "versionName '3.8.2'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.27 version bump mismatch: code={n1}, name={n2}")
GRADLE.write_text(s)
print("PASS: Launcher version 3.8.2 (PBS v1.0.27)")
