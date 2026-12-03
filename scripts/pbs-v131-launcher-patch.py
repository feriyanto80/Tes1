from pathlib import Path
import re
J=Path("launcher/app/src/main/java/com/gathin/tvhome")
def replace_exact(s, old, new, label):
    n=s.count(old)
    if n!=1: raise RuntimeError(f"{label}: expected 1, found {n}")
    return s.replace(old,new,1)
p=J/"HomeWidgets.java"
s=p.read_text()
old='''    void onGridScrolled(int offsetPx) {
        // PBS v1.0.26: dashboard is a persistent sibling of the app grid.
        // Scroll events from the app list must never hide or move the widgets.
        if (row.getVisibility() == View.VISIBLE && row.getAlpha() != 1f) {
            row.animate().cancel();
            row.setAlpha(1f);
        }
    }'''
new='''    void onGridScrolled(int offsetPx) {
        // YUD/Sola native scroll: keep the dashboard's measured space intact,
        // but hide its overlay while applications travel through that space.
        boolean away = offsetPx > 4 * density;
        if (away == faded) return;
        faded = away;
        row.animate().cancel();
        if (away) row.setAlpha(0f);
        else row.animate().alpha(1f).setDuration(160).start();
    }'''
s=replace_exact(s,old,new,"restore native widget scroll visibility")
p.write_text(s)
p=J/"MainActivity.java"
m=p.read_text()
m=replace_exact(m,"        grid.setClipToPadding(true);\n        rtlAppGrid", "        grid.setClipToPadding(pbsFixedDock);\n        rtlAppGrid","allow native scroll through top/bottom content padding")
m=replace_exact(m,"if (widgets != null) widgets.onGridScrolled(rv.computeVerticalScrollOffset());","if (widgets != null) widgets.onGridScrolled(rv.canScrollVertically(-1) ? rv.computeVerticalScrollOffset() : 0);","restore dashboard when dock returns to top")
# Preserve the native dock, its existing reorder actions and measured padding.
assert "pbsFixedDock = false;" in m
assert "if (dockRow && !pbsFixedDock) grid.addItemDecoration" in m
assert "widgets.bottomInRoot()" in m
assert "grid.smoothScrollBy(0, dy)" in m
p.write_text(m)
g=Path("launcher/app/build.gradle")
v=g.read_text()
v=replace_exact(v,"versionCode 40","versionCode 41","launcher version code")
v=replace_exact(v,"versionName '3.8.5'","versionName '3.8.6'","launcher version name")
g.write_text(v)
assert "row.setAlpha(0f)" in s and "row.animate().alpha(1f)" in s
assert "grid.setClipToPadding(pbsFixedDock)" in m
print("PASS: native scrollable dock/grid, dashboard visibility follows scroll, measured clearance and native reorder retained; Launcher 3.8.6")
