from pathlib import Path
import re
J=Path("launcher/app/src/main/java/com/gathin/tvhome")
p=J/"PbsBrandLogo.java"
s=p.read_text()
def rep(old,new):
    global s
    if s.count(old)!=1: raise RuntimeError("Brand anchor mismatch: "+old[:100])
    s=s.replace(old,new,1)
rep("    static void install(Activity a, View settings) {", """    static boolean isVisible(View controls) {
        if (controls == null || !(controls.getParent() instanceof ViewGroup)) return false;
        View brand = ((ViewGroup) controls.getParent()).findViewWithTag("pbs-brand-header-row");
        return brand != null && brand.getVisibility() == View.VISIBLE;
    }

    static void install(Activity a, View settings) {""")
rep('        row.setTag("pbs-brand-header-row");','''        row.setTag("pbs-brand-header-row");
        row.setId(View.generateViewId());
        row.setVisibility(View.GONE);''')
rep("row.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);","row.setGravity(Gravity.RIGHT | Gravity.CENTER_VERTICAL);")
rep("title.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);","title.setGravity(Gravity.RIGHT | Gravity.CENTER_VERTICAL);")
rep("new LinearLayout.LayoutParams(dp(a, 260), dp(a, 42))","new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(a, 42))")
rep("        final int originalLeftMinHeight = left.getMinimumHeight();", """        final RelativeLayout.LayoutParams[] originalButtons = {null};
        final float[] originalTranslation = {0f};
        final Runnable restoreControls = () -> {
            if (originalButtons[0] == null) return;
            buttons.setLayoutParams(new RelativeLayout.LayoutParams(originalButtons[0]));
            buttons.setTranslationY(originalTranslation[0]);
            originalButtons[0] = null;
        };
        final Runnable placeControls = () -> {
            RelativeLayout.LayoutParams lp = (RelativeLayout.LayoutParams) buttons.getLayoutParams();
            if (originalButtons[0] == null) {
                originalButtons[0] = new RelativeLayout.LayoutParams(lp);
                originalTranslation[0] = buttons.getTranslationY();
            }
            int gap = dp(a, 12);
            if (lp.getRule(RelativeLayout.BELOW) != row.getId()
                    || lp.getRule(RelativeLayout.ALIGN_TOP) != 0
                    || lp.getRule(RelativeLayout.ALIGN_BOTTOM) != 0
                    || lp.getRule(RelativeLayout.ALIGN_PARENT_TOP) != 0
                    || lp.getRule(RelativeLayout.CENTER_VERTICAL) != 0
                    || lp.topMargin != gap) {
                lp.removeRule(RelativeLayout.ALIGN_TOP);
                lp.removeRule(RelativeLayout.ALIGN_BOTTOM);
                lp.removeRule(RelativeLayout.ALIGN_PARENT_TOP);
                lp.removeRule(RelativeLayout.ALIGN_PARENT_BOTTOM);
                lp.removeRule(RelativeLayout.CENTER_VERTICAL);
                lp.removeRule(RelativeLayout.CENTER_IN_PARENT);
                lp.removeRule(RelativeLayout.ABOVE);
                lp.addRule(RelativeLayout.BELOW, row.getId());
                lp.topMargin = gap;
                lp.bottomMargin = dp(a, 6);
                buttons.setLayoutParams(lp);
            }
            if (buttons.getTranslationY() != 0f) buttons.setTranslationY(0f);
        };""")
rep("""                        if (left.getMinimumHeight() != originalLeftMinHeight) {
                            left.setMinimumHeight(originalLeftMinHeight);
                            header.requestLayout();
                        }""","                        restoreControls.run();")
rep("""                        int gap = dp(a, 12);
                        int buttonHeight = buttons.getHeight() > 0 ? buttons.getHeight() : dp(a, 36);
                        int requiredMinHeight = buttonHeight + rowHeight + gap + dp(a, 6);
                        int minHeight = Math.max(originalLeftMinHeight, requiredMinHeight);
                        if (left.getMinimumHeight() != minHeight) {
                            left.setMinimumHeight(minHeight);
                            header.requestLayout();
                            header.postDelayed(this, 100);
                            return;
                        }
""","")
rep("                        title.setMaxWidth(dp(a, 260));", """                        int available = header.getWidth() > 0 ? header.getWidth()
                                : a.getResources().getDisplayMetrics().widthPixels - dp(a, 112);
                        int maxText = Math.max(dp(a, 80), Math.min(dp(a, 420),
                                (int)(available * 0.48f) - logoWidth - dp(a, 8)));
                        if (title.getMaxWidth() != maxText) title.setMaxWidth(maxText);
                        // WRAP_CONTENT removes the empty fixed-width space after the company name.
                        // The brand's visible right edge now follows the gear's right edge.
                        RelativeLayout.LayoutParams bp = (RelativeLayout.LayoutParams) buttons.getLayoutParams();
                        RelativeLayout.LayoutParams rp = (RelativeLayout.LayoutParams) row.getLayoutParams();
                        int endInset = Math.max(0, bp.rightMargin + buttons.getPaddingRight());
                        if (settings != null && settings.getParent() == buttons
                                && settings.getWidth() > 0 && buttons.getWidth() > 0) {
                            endInset = Math.max(0, bp.rightMargin + buttons.getWidth() - settings.getRight());
                        }
                        if (rp.rightMargin != endInset) {
                            rp.rightMargin = endInset;
                            rp.setMarginEnd(endInset);
                            row.setLayoutParams(rp);
                        }""")
rep('                        android.util.Log.i("PBSBrand", "Brand aligned above top controls; gap=12dp, right-aligned.");','                        placeControls.run();')
rep("""                    int required = buttons.getHeight() + dp(a, 42) + dp(a, 12) + dp(a, 6);
                    if (left.getMinimumHeight() < required) {
                        left.setMinimumHeight(required);
                        header.requestLayout();
                    }""","                    placeControls.run();")
# Re-apply after measurement, but only when actual dimensions changed.
rep("        header.post(refresh);\n    }","""        header.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or_,ob) -> {
            if (l != ol || t != ot || r != or_ || b != ob) {
                header.removeCallbacks(refresh);
                header.post(refresh);
            }
        });
        buttons.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or_,ob) -> {
            if (l != ol || t != ot || r != or_ || b != ob) {
                header.removeCallbacks(refresh);
                header.post(refresh);
            }
        });
        header.post(refresh);
    }""")
p.write_text(s)
main=J/"MainActivity.java"
m=main.read_text()
old="""        Runnable align = () -> buttons.setTranslationY(clockRow.getTop() + clock.getTop()
                + (clock.getHeight() - buttons.getHeight()) / 2f);"""
new="""        Runnable align = () -> {
            if (PbsBrandLogo.isVisible(buttons)) {
                buttons.setTranslationY(0f);
            } else {
                buttons.setTranslationY(clockRow.getTop() + clock.getTop()
                        + (clock.getHeight() - buttons.getHeight()) / 2f);
            }
        };"""
if m.count(old)!=1: raise RuntimeError("Original clock alignment callback mismatch")
main.write_text(m.replace(old,new,1))
g=Path("launcher/app/build.gradle")
v=g.read_text()
assert v.count("versionCode 38")==1 and v.count("versionName '3.8.3'")==1
g.write_text(v.replace("versionCode 38","versionCode 39").replace("versionName '3.8.3'","versionName '3.8.4'"))
assert "new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(a, 42))" in s
assert "lp.addRule(RelativeLayout.BELOW, row.getId());" in s
assert "lp.topMargin = gap;" in s and "int gap = dp(a, 12);" in s
assert "buttons.getWidth() - settings.getRight()" in s
assert "originalLeftMinHeight" not in s
assert "PbsBrandLogo.isVisible(buttons)" in main.read_text()
print("PASS: v1.0.29 true right-edge branding, explicit controls below brand, native layout restored when disabled; launcher 3.8.4")
