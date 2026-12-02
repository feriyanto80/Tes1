from pathlib import Path
import re

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
GRADLE = Path("launcher/app/build.gradle")

def replace_once(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

# ---------------------------------------------------------------------------
# 1. PBS brand: a measured, right-aligned brand row ABOVE Wi-Fi/Settings.
#    The header reserves real space for the brand row plus a 12dp gap, so the
#    logo never shares the Wi-Fi/gear row or clips against it.
# ---------------------------------------------------------------------------
brand_source = r'''package com.gathin.tvhome;

import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.RelativeLayout;
import android.widget.TextView;

import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;

import org.json.JSONObject;

final class PbsBrandLogo {
    private static final String COMPANY = "PT. PANCA BASWARA SAKTI";

    private static int dp(Activity a, float value) {
        return Math.round(value * a.getResources().getDisplayMetrics().density);
    }

    static void install(Activity a, View settings) {
        View left = a.findViewById(R.id.leftBlock);
        View buttons = a.findViewById(R.id.topButtons);
        if (left == null || buttons == null || !(left.getParent() instanceof RelativeLayout)) return;
        RelativeLayout header = (RelativeLayout) left.getParent();
        if (header.findViewWithTag("pbs-brand-header-row") != null) return;

        LinearLayout row = new LinearLayout(a);
        row.setTag("pbs-brand-header-row");
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        row.setFocusable(false);
        row.setClickable(false);
        row.setClipChildren(false);
        row.setClipToPadding(false);
        row.setElevation(dp(a, 4));
        row.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);

        ImageView logo = new ImageView(a);
        logo.setVisibility(View.GONE);
        logo.setScaleType(ImageView.ScaleType.FIT_CENTER);
        logo.setFocusable(false);
        logo.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);

        TextView fallback = new TextView(a);
        fallback.setVisibility(View.GONE);
        fallback.setText("PBS");
        fallback.setTextColor(0xFFFFFFFF);
        fallback.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        fallback.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        fallback.setGravity(Gravity.CENTER);
        GradientDrawable mark = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                new int[]{0xFF0E6B86, 0xFF153A68, 0xFF4A286D});
        mark.setCornerRadius(dp(a, 7));
        mark.setStroke(dp(a, 1), 0x99FFFFFF);
        fallback.setBackground(mark);

        TextView title = new TextView(a);
        title.setSingleLine(true);
        title.setMaxLines(1);
        title.setEllipsize(TextUtils.TruncateAt.END);
        title.setTextColor(0xFFFFFFFF);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        title.setIncludeFontPadding(false);
        title.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        title.setShadowLayer(dp(a, 2), 0, dp(a, 1), 0xAA000000);

        LinearLayout.LayoutParams logoParams = new LinearLayout.LayoutParams(dp(a, 48), dp(a, 38));
        logoParams.setMarginEnd(dp(a, 8));
        row.addView(logo, logoParams);

        LinearLayout.LayoutParams fallbackParams = new LinearLayout.LayoutParams(dp(a, 42), dp(a, 30));
        fallbackParams.setMarginEnd(dp(a, 8));
        row.addView(fallback, fallbackParams);

        LinearLayout.LayoutParams titleParams = new LinearLayout.LayoutParams(dp(a, 260), dp(a, 42));
        row.addView(title, titleParams);

        // Brand is anchored to the same right edge as the top controls, but occupies
        // its own row above them. leftBlock is expanded only when the controls need room.
        RelativeLayout.LayoutParams rowParams = new RelativeLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(a, 42));
        rowParams.addRule(RelativeLayout.ALIGN_PARENT_END);
        rowParams.addRule(RelativeLayout.ALIGN_PARENT_TOP);
        rowParams.rightMargin = dp(a, 0);
        header.addView(row, rowParams);

        Bitmap bundled = null;
        try (InputStream in = a.getAssets().open("pbs-default-brand.webp")) {
            bundled = BitmapFactory.decodeStream(in);
        } catch (Exception e) {
            android.util.Log.w("PBSBrand", "Default logo unavailable; PBS monogram fallback will be shown.", e);
        }
        final Bitmap defaultLogo = bundled;
        final int originalLeftMinHeight = left.getMinimumHeight();
        final long[] lastRevision = {Long.MIN_VALUE};
        final boolean[] enabled = {true};
        final Bitmap[] chosen = {defaultLogo};
        final String[] company = {COMPANY};
        final int[] logoScale = {100};
        final int[] textScale = {100};

        final Runnable refresh = new Runnable() {
            @Override public void run() {
                if (a.isDestroyed() || a.isFinishing() || !header.isAttachedToWindow()) return;
                try {
                    File root = Config.dir(a);
                    File brandDir = root == null ? null : new File(root, "pbs-brand");
                    File cfg = brandDir == null ? null : new File(brandDir, "pbs-brand-logo.json");
                    File image = brandDir == null ? null : new File(brandDir, "pbs-brand-logo.png");
                    if (root != null && (cfg == null || !cfg.isFile())) cfg = new File(root, "pbs-brand-logo.json");
                    if (root != null && (image == null || !image.isFile())) image = new File(root, "pbs-brand-logo.png");

                    long revision = (cfg != null && cfg.isFile() ? cfg.lastModified() * 31 + cfg.length() : 0)
                            + (image != null && image.isFile() ? image.lastModified() * 17 + image.length() : 0);
                    if (lastRevision[0] != revision) {
                        JSONObject json = new JSONObject();
                        if (cfg != null && cfg.isFile() && cfg.length() > 0 && cfg.length() < 4096) {
                            try (FileInputStream in = new FileInputStream(cfg);
                                 java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream()) {
                                byte[] buffer = new byte[1024];
                                int n;
                                while ((n = in.read(buffer)) != -1) out.write(buffer, 0, n);
                                json = new JSONObject(new String(out.toByteArray(), java.nio.charset.StandardCharsets.UTF_8));
                            }
                        }

                        Bitmap selected = defaultLogo;
                        if (!json.optBoolean("useDefault", false) && image != null && image.isFile()
                                && image.length() > 0 && image.length() <= 2 * 1024 * 1024) {
                            BitmapFactory.Options bounds = new BitmapFactory.Options();
                            bounds.inJustDecodeBounds = true;
                            BitmapFactory.decodeFile(image.getPath(), bounds);
                            if (bounds.outWidth > 0 && bounds.outHeight > 0
                                    && bounds.outWidth <= 2048 && bounds.outHeight <= 2048) {
                                Bitmap custom = BitmapFactory.decodeFile(image.getPath());
                                if (custom != null) selected = custom;
                            }
                        }

                        chosen[0] = selected;
                        enabled[0] = json.optBoolean("enabled", true);
                        logoScale[0] = Math.max(40, Math.min(140, json.optInt("size", 100)));
                        textScale[0] = Math.max(60, Math.min(140, json.optInt("textSize", 100)));
                        String name = json.optString("company", COMPANY).trim();
                        company[0] = name.isEmpty() ? COMPANY : (name.length() > 80 ? name.substring(0, 80) : name);
                        lastRevision[0] = revision;
                    }

                    if (!enabled[0]) {
                        row.setVisibility(View.GONE);
                        if (left.getMinimumHeight() != originalLeftMinHeight) {
                            left.setMinimumHeight(originalLeftMinHeight);
                            header.requestLayout();
                        }
                    } else {
                        title.setText(company[0]);

                        int rowHeight = Math.max(dp(a, 34), Math.min(dp(a, 56),
                                dp(a, 42f * logoScale[0] / 100f)));
                        int gap = dp(a, 12);
                        int buttonHeight = buttons.getHeight() > 0 ? buttons.getHeight() : dp(a, 36);
                        int requiredMinHeight = buttonHeight + rowHeight + gap + dp(a, 6);
                        int minHeight = Math.max(originalLeftMinHeight, requiredMinHeight);
                        if (left.getMinimumHeight() != minHeight) {
                            left.setMinimumHeight(minHeight);
                            header.requestLayout();
                            header.postDelayed(this, 100);
                            return;
                        }

                        ViewGroup.LayoutParams rowLp = row.getLayoutParams();
                        if (rowLp.height != rowHeight) {
                            rowLp.height = rowHeight;
                            row.setLayoutParams(rowLp);
                        }

                        int logoHeight = Math.max(dp(a, 20),
                                Math.min(rowHeight - dp(a, 4), dp(a, 38f * logoScale[0] / 100f)));
                        Bitmap selected = chosen[0];
                        int logoWidth = selected != null && selected.getHeight() > 0
                                ? Math.min(Math.round(logoHeight * selected.getWidth() / (float) selected.getHeight()), dp(a, 92))
                                : dp(a, 48);

                        ViewGroup.LayoutParams logoLp = logo.getLayoutParams();
                        if (logoLp.width != logoWidth || logoLp.height != logoHeight) {
                            logoLp.width = logoWidth;
                            logoLp.height = logoHeight;
                            logo.setLayoutParams(logoLp);
                        }
                        ViewGroup.LayoutParams fallbackLp = fallback.getLayoutParams();
                        int fallbackHeight = Math.max(dp(a, 24), logoHeight);
                        if (fallbackLp.height != fallbackHeight) {
                            fallbackLp.height = fallbackHeight;
                            fallback.setLayoutParams(fallbackLp);
                        }
                        ViewGroup.LayoutParams titleLp = title.getLayoutParams();
                        if (titleLp.height != rowHeight) {
                            titleLp.height = rowHeight;
                            title.setLayoutParams(titleLp);
                        }

                        title.setTextSize(TypedValue.COMPLEX_UNIT_SP,
                                Math.max(9f, Math.min(17f, 12f * textScale[0] / 100f)));
                        title.setMaxWidth(dp(a, 260));

                        if (selected != null) {
                            logo.setImageBitmap(selected);
                            logo.setVisibility(View.VISIBLE);
                            fallback.setVisibility(View.GONE);
                        } else {
                            logo.setImageDrawable(null);
                            logo.setVisibility(View.GONE);
                            fallback.setVisibility(View.VISIBLE);
                        }
                        row.setVisibility(View.VISIBLE);
                        android.util.Log.i("PBSBrand", "Brand aligned above top controls; gap=12dp, right-aligned.");
                    }
                } catch (Exception e) {
                    android.util.Log.w("PBSBrand", "Brand refresh failed; keeping visible company fallback.", e);
                    title.setText(COMPANY);
                    logo.setVisibility(View.GONE);
                    fallback.setVisibility(View.VISIBLE);
                    row.setVisibility(View.VISIBLE);
                    int required = buttons.getHeight() + dp(a, 42) + dp(a, 12) + dp(a, 6);
                    if (left.getMinimumHeight() < required) {
                        left.setMinimumHeight(required);
                        header.requestLayout();
                    }
                }
                header.postDelayed(this, 2000);
            }
        };

        header.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View v) {
                header.removeCallbacks(refresh);
                header.post(refresh);
            }
            @Override public void onViewDetachedFromWindow(View v) {
                header.removeCallbacks(refresh);
            }
        });
        header.post(refresh);
    }
}
'''
(J / "PbsBrandLogo.java").write_text(brand_source)

# ---------------------------------------------------------------------------
# 2. Restore Sola-style card sizing while retaining the 1..5 row control.
#    Each visual row now measures its tallest card (including the 155/175/190dp
#    skins); the container height is the sum of real row heights plus row gaps.
# ---------------------------------------------------------------------------
p = J / "HomeWidgets.java"
home = p.read_text()
pattern = re.compile(r"    private void arrangeCards\(\) \{.*?\n    \}", re.S)
replacement = r'''    private int cardHeightDp(View card) {
        if (card == prayerCard) {
            int skin = prayerSkinOf(prefs);
            return skin == 1 ? BIG_DP : skin == 2 ? BAR_DP : ROW_DP;
        }
        if (card == ballCard) {
            return ballSkinOf(prefs) == 1 ? FULL_DP : ROW_DP;
        }
        return ROW_DP;
    }

    private void arrangeCards() {
        android.widget.LinearLayout container = (android.widget.LinearLayout) row;
        container.setOrientation(android.widget.LinearLayout.VERTICAL);
        container.setGravity(android.view.Gravity.START | android.view.Gravity.TOP);
        container.setClipChildren(false);
        container.setClipToPadding(false);

        String order = orderOf(prefs);
        View[] allCards = new View[5];
        for (int i = 0; i < 3; i++) {
            char c = order.charAt(i);
            allCards[i] = c == 'p' ? prayerCard : c == 'k' ? calCard : ballCard;
        }
        allCards[3] = weatherCard;
        allCards[4] = resourceCard;

        java.util.ArrayList<View> visible = new java.util.ArrayList<>();
        StringBuilder mask = new StringBuilder();
        for (View card : allCards) {
            boolean show = card != null && card.getVisibility() == View.VISIBLE;
            mask.append(show ? '1' : '0');
            if (show) visible.add(card);
        }

        int perRow = Math.max(1, Math.min(5, prefs.getInt(PREF_WIDGETS_PER_ROW, 3)));
        boolean stretch = prefs.getBoolean(PREF_STRETCH, true);
        boolean sameHeight = prefs.getBoolean(PREF_SAME_HEIGHT, true);
        int align = Math.max(0, Math.min(2, prefs.getInt(PREF_ALIGN, 0)));
        int gap = Math.round(14 * density);
        int rowGap = Math.round(10 * density);
        int rowWidth = container.getWidth() > 0 ? container.getWidth()
                : activity.getResources().getDisplayMetrics().widthPixels - Math.round(132 * density);
        rowWidth = Math.max(1, rowWidth - container.getPaddingLeft() - container.getPaddingRight());

        int rowCount = (visible.size() + perRow - 1) / perRow;
        int[] rowHeights = new int[rowCount];
        int targetHeight = 0;
        for (int rowIndex = 0; rowIndex < rowCount; rowIndex++) {
            int start = rowIndex * perRow;
            int end = Math.min(visible.size(), start + perRow);
            int maxDp = ROW_DP;
            for (int i = start; i < end; i++) maxDp = Math.max(maxDp, cardHeightDp(visible.get(i)));
            rowHeights[rowIndex] = Math.max(1, Math.round(maxDp * density));
            targetHeight += rowHeights[rowIndex];
            if (rowIndex > 0) targetHeight += rowGap;
        }

        String layoutKey = order + "|" + mask + "|" + perRow + "|" + stretch + "|" + align
                + "|" + rowWidth + "|" + sameHeight + "|" + prayerSkinOf(prefs) + "|"
                + ballSkinOf(prefs) + "|" + java.util.Arrays.toString(rowHeights);
        ViewGroup.LayoutParams currentContainerParams = container.getLayoutParams();
        if (layoutKey.equals(lastArrangementKey)
                && arrangementIntact(container, visible, perRow)
                && currentContainerParams != null && currentContainerParams.height == targetHeight) return;

        // Remove the legacy XML wrappers and release every card before rebuilding rows.
        container.removeAllViews();
        for (View card : allCards) {
            if (card != null && card.getParent() instanceof android.view.ViewGroup) {
                ((android.view.ViewGroup) card.getParent()).removeView(card);
            }
        }

        if (visible.isEmpty()) {
            container.setVisibility(View.GONE);
            android.view.ViewGroup.LayoutParams emptyParams = container.getLayoutParams();
            if (emptyParams != null && emptyParams.height != 0) {
                emptyParams.height = 0;
                container.setLayoutParams(emptyParams);
            }
            lastArrangementKey = layoutKey;
            container.requestLayout();
            return;
        }

        container.setVisibility(View.VISIBLE);
        android.view.ViewGroup.LayoutParams rootParams = container.getLayoutParams();
        if (rootParams != null && rootParams.height != targetHeight) {
            rootParams.height = targetHeight;
            container.setLayoutParams(rootParams);
        }

        int gravity = stretch || align == 0 ? android.view.Gravity.START
                : align == 1 ? android.view.Gravity.CENTER_HORIZONTAL : android.view.Gravity.END;
        int fixedWidth = Math.max(1, (rowWidth - (perRow - 1) * gap) / perRow);

        for (int rowIndex = 0; rowIndex < rowCount; rowIndex++) {
            int start = rowIndex * perRow;
            int end = Math.min(visible.size(), start + perRow);
            android.widget.LinearLayout line = new android.widget.LinearLayout(activity);
            line.setOrientation(android.widget.LinearLayout.HORIZONTAL);
            line.setBaselineAligned(false);
            line.setGravity(gravity | android.view.Gravity.TOP);
            line.setClipChildren(false);
            line.setClipToPadding(false);

            android.widget.LinearLayout.LayoutParams lineParams =
                    new android.widget.LinearLayout.LayoutParams(
                            android.view.ViewGroup.LayoutParams.MATCH_PARENT, rowHeights[rowIndex]);
            if (rowIndex > 0) lineParams.topMargin = rowGap;
            container.addView(line, lineParams);

            for (int i = start; i < end; i++) {
                View card = visible.get(i);
                int cardHeight = sameHeight
                        ? android.view.ViewGroup.LayoutParams.MATCH_PARENT
                        : Math.round(cardHeightDp(card) * density);
                android.widget.LinearLayout.LayoutParams cardParams = stretch
                        ? new android.widget.LinearLayout.LayoutParams(0, cardHeight, 1f)
                        : new android.widget.LinearLayout.LayoutParams(fixedWidth, cardHeight);
                if (i > start) cardParams.setMarginStart(gap);
                line.addView(card, cardParams);
            }
        }

        lastArrangementKey = layoutKey;
        container.requestLayout();
        android.util.Log.i("PBS_WIDGETS", "Sola-style widget rows: visible=" + visible.size()
                + ", perRow=" + perRow + ", rows=" + rowCount
                + ", heights=" + java.util.Arrays.toString(rowHeights)
                + ", totalHeightPx=" + targetHeight);
    }'''
home, n = pattern.subn(replacement, home, count=1)
if n != 1:
    raise RuntimeError(f"HomeWidgets.arrangeCards replacement mismatch: {n}")
p.write_text(home)

# ---------------------------------------------------------------------------
# 3. Reflow the app grid against the widget row's ACTUAL rendered bottom.
#    This prevents the focused app glass from appearing over prayer/calendar/
#    football cards after a cold start, skin change, or display-size change.
# ---------------------------------------------------------------------------
p = J / "MainActivity.java"
main = p.read_text()

legacy_pattern = re.compile(
    r"        if \(widgets != null && MainActivity\.this\.dockRow\) \{.*?\n        \}",
    re.S
)
legacy_replacement = r'''        if (widgets != null) {
                View header = (View) findViewById(R.id.leftBlock).getParent();
                widgets.placeUnder(header, root);
                int[] rootAt = new int[2], gridAt = new int[2];
                root.getLocationInWindow(rootAt);
                grid.getLocationInWindow(gridAt);
                int widgetsBottom = widgets.bottomInRoot();
                if (widgetsBottom > 0) {
                    int shelf = cfg.dockTitle
                            ? Math.max(hero.getMeasuredHeight(), (int) (56 * density)) : 0;
                    int gridTop = gridAt[1] - rootAt[1];
                    int requiredTop = widgetsBottom - gridTop + shelf + (int) (32 * density);
                    want = Math.max(want, Math.max(0, requiredTop));
                }
            }'''
main, n1 = legacy_pattern.subn(legacy_replacement, main, count=1)
if n1 != 1:
    raise RuntimeError(f"Legacy widget/grid reflow replacement mismatch: {n1}")

# Also harden the dormant fixed-dock branch so a future layout switch cannot
# reintroduce the old estimated-header calculation.
fixed_old = '''                if (widgets != null) {
                    View header = (View) findViewById(R.id.leftBlock).getParent();
                    int[] rootAt = new int[2], headerAt = new int[2], gridAt = new int[2];
                    root.getLocationInWindow(rootAt);
                    header.getLocationInWindow(headerAt);
                    grid.getLocationInWindow(gridAt);
                    int widgetsBottom = headerAt[1] - rootAt[1] + header.getHeight()
                            + (int) (14 * density) + widgets.heightPx();
                    want = Math.max(want, widgetsBottom - (gridAt[1] - rootAt[1]) + (int) (14 * density));
                }'''
fixed_new = '''                if (widgets != null) {
                    View header = (View) findViewById(R.id.leftBlock).getParent();
                    widgets.placeUnder(header, root);
                    int[] rootAt = new int[2], gridAt = new int[2];
                    root.getLocationInWindow(rootAt);
                    grid.getLocationInWindow(gridAt);
                    int widgetsBottom = widgets.bottomInRoot();
                    if (widgetsBottom > 0) {
                        int gridTop = gridAt[1] - rootAt[1];
                        int requiredTop = widgetsBottom - gridTop + (int) (18 * density);
                        want = Math.max(want, Math.max(0, requiredTop));
                    }
                }'''
replace_once(p, fixed_old, fixed_new, "use actual widget bottom in fixed-dock reflow", count=2)
main = p.read_text()

# ---------------------------------------------------------------------------
# 4. Launcher version and structural regression checks.
# ---------------------------------------------------------------------------
s = GRADLE.read_text()
s, n1 = re.subn(r"versionCode\s+37\b", "versionCode 38", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.8\.2'", "versionName '3.8.3'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.28 version bump mismatch: code={n1}, name={n2}")
GRADLE.write_text(s)

brand = (J / "PbsBrandLogo.java").read_text()
home = (J / "HomeWidgets.java").read_text()
layout = Path("launcher/app/src/main/res/layout/activity_main.xml").read_text()
checks = {
    "PBS brand is aligned to the upper-right": "RelativeLayout.ALIGN_PARENT_END" in brand and "RelativeLayout.ALIGN_PARENT_TOP" in brand,
    "company text is to the right of the logo": brand.index("row.addView(logo, logoParams)") < brand.index("row.addView(title, titleParams)"),
    "brand row reserves a 12dp gap above Wi-Fi/Settings": "int gap = dp(a, 12);" in brand and "requiredMinHeight = buttonHeight + rowHeight + gap" in brand,
    "brand right edge aligns with controls": "rowParams.rightMargin = dp(a, 0);" in brand,
    "old left/below-clock brand placement removed": "RelativeLayout.ALIGN_PARENT_START" not in brand and "RelativeLayout.BELOW" not in brand,
    "widget row retains 1..5 setting": "PREF_WIDGETS_PER_ROW" in home and "Math.min(5" in home,
    "Sola widget card heights follow their selected skins": "cardHeightDp(View card)" in home and "FULL_DP" in home and "BIG_DP" in home,
    "each widget row has an adaptive measured height": "rowHeights[rowIndex]" in home and "targetHeight += rowHeights[rowIndex]" in home,
    "widget arrangement remains self-healing": "arrangementIntact(container, visible, perRow)" in home,
    "dashboard remains persistent": "dashboard is a persistent sibling" in home,
    "grid reflow uses actual widget bottom": "widgets.bottomInRoot()" in main and "widgets.placeUnder(header, root)" in main,
    "grid clips app tiles to its content bounds": "grid.setClipToPadding(true);" in main,
    "separate dock compatibility view stays hidden": 'android:id="@+id/dockGrid"' in layout and 'android:visibility="gone"' in layout,
    "Launcher 3.8.3": "versionCode 38" in GRADLE.read_text() and "3.8.3" in GRADLE.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.28 launcher structural checks failed")
print("PASS: Launcher v1.0.28 measured PBS branding, adaptive Sola widget rows, and actual widget/grid clearance")
