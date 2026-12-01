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

# ---------------------------------------------------------------------------
# 1. Five-widget responsive grid: one through five cards per row.
# ---------------------------------------------------------------------------
p = J / "HomeWidgets.java"
edit(p,
'''    static final String PREF_SHOW_RESOURCE_CENTER = "widget_resource_center";''',
'''    static final String PREF_SHOW_RESOURCE_CENTER = "widget_resource_center";
    static final String PREF_WIDGETS_PER_ROW = "widget_widgets_per_row";''',
"add Widgets in a Row preference")

s = p.read_text()
field = "    private final android.widget.LinearLayout primaryRow, secondaryRow;\n"
if s.count(field) != 1:
    raise RuntimeError("Legacy primary/secondary row field anchor mismatch")
s = s.replace(field, "", 1)
init = '''        primaryRow = row.findViewById(R.id.widgetRowPrimary);
        secondaryRow = row.findViewById(R.id.widgetRowSecondary);
'''
if s.count(init) != 1:
    raise RuntimeError("Legacy primary/secondary row constructor anchor mismatch")
s = s.replace(init, "", 1)

pattern = re.compile(r"    private void arrangeCards\(\) \{.*?\n    private String lastStyleKey = \"\";", re.S)
replacement = r'''    private String lastStyleKey = "";
    private String lastArrangementKey = "";

    /**
     * Rebuild the Home dashboard into N horizontal rows. The old primary/secondary
     * XML wrappers are only an inflation scaffold; all five cards are detached and
     * re-parented into deterministic rows on the first arrangement.
     */
    private void arrangeCards() {
        android.widget.LinearLayout container = (android.widget.LinearLayout) row;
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
        int align = Math.max(0, Math.min(2, prefs.getInt(PREF_ALIGN, 0)));
        int gap = Math.round(14 * density);
        int rowGap = Math.round(10 * density);
        int rowWidth = container.getWidth() > 0 ? container.getWidth()
                : activity.getResources().getDisplayMetrics().widthPixels - Math.round(132 * density);
        int rowCount = (visible.size() + perRow - 1) / perRow;

        String layoutKey = order + "|" + mask + "|" + perRow + "|" + stretch + "|" + align + "|" + rowWidth;
        if (layoutKey.equals(lastArrangementKey) && container.getChildCount() == rowCount) return;

        // Remove the two legacy XML wrappers and release their card children.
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
        container.setClipChildren(false);
        container.setClipToPadding(false);

        int cardHeight = Math.round(140 * density);
        int targetHeight = rowCount * cardHeight + Math.max(0, rowCount - 1) * rowGap;
        android.view.ViewGroup.LayoutParams rootParams = container.getLayoutParams();
        if (rootParams != null && rootParams.height != targetHeight) {
            rootParams.height = targetHeight;
            container.setLayoutParams(rootParams);
        }

        int gravity = stretch || align == 0 ? android.view.Gravity.START
                : align == 1 ? android.view.Gravity.CENTER_HORIZONTAL : android.view.Gravity.END;
        int fixedWidth = Math.max(1, (rowWidth - (perRow - 1) * gap) / perRow);

        for (int start = 0; start < visible.size(); start += perRow) {
            int end = Math.min(visible.size(), start + perRow);
            android.widget.LinearLayout line = new android.widget.LinearLayout(activity);
            line.setOrientation(android.widget.LinearLayout.HORIZONTAL);
            line.setBaselineAligned(false);
            line.setGravity(gravity | android.view.Gravity.TOP);
            line.setClipChildren(false);
            line.setClipToPadding(false);

            android.widget.LinearLayout.LayoutParams lineParams =
                    new android.widget.LinearLayout.LayoutParams(
                            android.view.ViewGroup.LayoutParams.MATCH_PARENT, cardHeight);
            if (start > 0) lineParams.topMargin = rowGap;
            container.addView(line, lineParams);

            for (int i = start; i < end; i++) {
                View card = visible.get(i);
                android.widget.LinearLayout.LayoutParams cardParams = stretch
                        ? new android.widget.LinearLayout.LayoutParams(0,
                                android.view.ViewGroup.LayoutParams.MATCH_PARENT, 1f)
                        : new android.widget.LinearLayout.LayoutParams(fixedWidth,
                                android.view.ViewGroup.LayoutParams.MATCH_PARENT);
                if (i > start) cardParams.setMarginStart(gap);
                line.addView(card, cardParams);
            }
        }

        lastArrangementKey = layoutKey;
        container.requestLayout();
        android.util.Log.i("PBS_WIDGETS", "Home widgets: visible=" + visible.size()
                + ", perRow=" + perRow + ", rows=" + rowCount + ", heightPx=" + targetHeight);
    }'''
s, n = pattern.subn(replacement, s, count=1)
if n != 1:
    raise RuntimeError("Dynamic widget row arrangement anchor mismatch")
p.write_text(s)

# ---------------------------------------------------------------------------
# 2. Persist and validate the Manager-selected row count on the TV.
# ---------------------------------------------------------------------------
p = J / "PbsManagerSettings.java"
edit(p,
'''        if (j.has("show_resource_center")) e.putBoolean(HomeWidgets.PREF_SHOW_RESOURCE_CENTER, j.getBoolean("show_resource_center"));''',
'''        if (j.has("show_resource_center")) e.putBoolean(HomeWidgets.PREF_SHOW_RESOURCE_CENTER, j.getBoolean("show_resource_center"));
        if (j.has("widgets_per_row")) {
            int count = j.getInt("widgets_per_row");
            if (count < 1 || count > 5)
                throw new IllegalArgumentException("Widgets in a Row harus bernilai 1 sampai 5.");
            e.putInt(HomeWidgets.PREF_WIDGETS_PER_ROW, count);
        }''',
"receive validated widget row count")

edit(p,
'''                + "\\nshow_resource_center=" + p.getBoolean(HomeWidgets.PREF_SHOW_RESOURCE_CENTER, false)
                + "\\nweather_mode="''',
'''                + "\\nshow_resource_center=" + p.getBoolean(HomeWidgets.PREF_SHOW_RESOURCE_CENTER, false)
                + "\\nwidgets_per_row=" + p.getInt(HomeWidgets.PREF_WIDGETS_PER_ROW, 3)
                + "\\nweather_mode="''',
"include widget row count in TV read-back")

# ---------------------------------------------------------------------------
# 3. Restore PBS branding and keep the live Wi-Fi SSID visible.
# ---------------------------------------------------------------------------
brand_source = r"""package com.gathin.tvhome;

import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Typeface;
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
import java.io.InputStream;
import org.json.JSONObject;

final class PbsBrandLogo {
    private static final String COMPANY = "PT. PANCA BASWARA SAKTI";
    private static int dp(Activity a, float value) {
        return Math.round(value * a.getResources().getDisplayMetrics().density);
    }

    static void install(Activity a, View settings) {
        View buttons = a.findViewById(R.id.topButtons);
        if (settings == null || buttons == null || !(buttons.getParent() instanceof RelativeLayout)) return;
        RelativeLayout header = (RelativeLayout) buttons.getParent();
        if (header.findViewWithTag("pbs-brand-header-row") != null) return;

        LinearLayout row = new LinearLayout(a);
        row.setTag("pbs-brand-header-row");
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.END | Gravity.CENTER_VERTICAL);
        row.setFocusable(false);
        row.setClickable(false);
        row.setClipChildren(false);
        row.setClipToPadding(false);
        row.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);

        TextView title = new TextView(a);
        title.setSingleLine(true);
        title.setEllipsize(TextUtils.TruncateAt.END);
        title.setTextColor(0xFFFFFFFF);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        title.setIncludeFontPadding(false);
        title.setGravity(Gravity.END | Gravity.CENTER_VERTICAL);
        title.setShadowLayer(dp(a, 3), 0, dp(a, 1), 0xAA000000);

        ImageView logo = new ImageView(a);
        logo.setScaleType(ImageView.ScaleType.FIT_CENTER);
        logo.setFocusable(false);
        logo.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);

        LinearLayout.LayoutParams titleParams =
                new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.MATCH_PARENT);
        titleParams.setMarginEnd(dp(a, 7));
        row.addView(title, titleParams);
        row.addView(logo, new LinearLayout.LayoutParams(dp(a, 44), dp(a, 40)));

        RelativeLayout.LayoutParams rowParams =
                new RelativeLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(a, 40));
        rowParams.addRule(RelativeLayout.ALIGN_PARENT_END);
        rowParams.addRule(RelativeLayout.ABOVE, R.id.topButtons);
        rowParams.bottomMargin = dp(a, 3);
        header.addView(row, rowParams);

        Bitmap defaultLogo = null;
        try (InputStream in = a.getAssets().open("pbs-default-brand.webp")) {
            defaultLogo = BitmapFactory.decodeStream(in);
        } catch (Exception e) {
            android.util.Log.w("PBSBrand", "Embedded PBS logo could not be decoded; company name fallback remains enabled.", e);
        }
        final Bitmap bundled = defaultLogo;
        final long[] lastRevision = {Long.MIN_VALUE};
        final int[] logoScale = {100};
        final int[] textScale = {100};
        final boolean[] enabled = {true};
        final Bitmap[] chosen = {bundled};
        final String[] company = {COMPANY};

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
                            try (java.io.FileInputStream in = new java.io.FileInputStream(cfg)) {
                                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
                                byte[] buffer = new byte[1024];
                                int n;
                                while ((n = in.read(buffer)) >= 0) out.write(buffer, 0, n);
                                json = new JSONObject(new String(out.toByteArray(), java.nio.charset.StandardCharsets.UTF_8));
                            }
                        }

                        Bitmap selected = bundled;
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
                        android.util.Log.i("PBSBrand", "Brand config loaded: enabled=" + enabled[0]
                                + ", logoAvailable=" + (chosen[0] != null) + ", company=" + company[0]);
                    }

                    if (!enabled[0]) {
                        row.setVisibility(View.GONE);
                    } else {
                        title.setText(company[0]);
                        int maxTitle = header.getWidth() > 0
                                ? Math.min(dp(a, 260), Math.max(dp(a, 140), header.getWidth() / 3))
                                : dp(a, 240);
                        title.setMaxWidth(maxTitle);
                        float textSp = Math.max(9f, Math.min(17f, 12f * textScale[0] / 100f));
                        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, textSp);

                        Bitmap selected = chosen[0];
                        if (selected != null && selected.getWidth() > 0 && selected.getHeight() > 0) {
                            int h = dp(a, 40f * logoScale[0] / 100f);
                            int w = Math.max(dp(a, 24), Math.min(dp(a, 92),
                                    Math.round(h * selected.getWidth() / (float) selected.getHeight())));
                            ViewGroup.LayoutParams lp = logo.getLayoutParams();
                            if (lp.width != w || lp.height != h) {
                                lp.width = w;
                                lp.height = h;
                                logo.setLayoutParams(lp);
                            }
                            logo.setImageBitmap(selected);
                            logo.setVisibility(View.VISIBLE);
                        } else {
                            logo.setImageDrawable(null);
                            logo.setVisibility(View.GONE);
                        }

                        // The company label remains visible even if a custom/default image is unavailable.
                        row.setVisibility(company[0].isEmpty() && selected == null ? View.GONE : View.VISIBLE);
                    }
                } catch (Exception e) {
                    android.util.Log.w("PBSBrand", "Brand refresh failed; retrying.", e);
                    // Keep the company identity visible during transient file/provider errors.
                    if (enabled[0]) {
                        title.setText(company[0]);
                        row.setVisibility(View.VISIBLE);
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
"""
(J / "PbsBrandLogo.java").write_text(brand_source)

main = J / "MainActivity.java"
s = main.read_text()
brand_call = "        PbsBrandLogo.install(this, btnSettings);"
if brand_call not in s:
    anchor = "        View btnSettings = findViewById(R.id.btnSettings);"
    if s.count(anchor) != 1:
        raise RuntimeError("PBS branding installation anchor missing from MainActivity")
    s = s.replace(anchor, anchor + "\n" + brand_call, 1)
if s.count(brand_call) != 1:
    raise RuntimeError("PBS branding install must be present exactly once")

edit(main,
'''        wifiIconOnly = iconOnlyButtons && cfg.wifiLabelWidth <= 0;''',
'''        // PBS home header must retain the live SSID label even when the other top buttons use icon-only styling.
        wifiIconOnly = false;''',
"keep SSID text mode")

edit(main,
'''        if (iconOnlyButtons) {
            if (cfg.wifiLabelWidth > 0) btnWifi.setMaxWidth(Math.round(cfg.wifiLabelWidth * density));
            else makeIconOnly(btnWifi);
            makeIconOnly((TextView) btnSettings);
        }''',
'''        if (iconOnlyButtons) {
            int pbsWifiWidth = cfg.wifiLabelWidth > 0 ? cfg.wifiLabelWidth : 180;
            btnWifi.setMaxWidth(Math.round(pbsWifiWidth * density));
            makeIconOnly((TextView) btnSettings);
        }''',
"show SSID while keeping Settings icon-only")
main.write_text(s)

# ---------------------------------------------------------------------------
# 4. Launcher version and static checks.
# ---------------------------------------------------------------------------
s = GRADLE.read_text()
s, n1 = re.subn(r"versionCode\s+33\b", "versionCode 34", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.7\.8'", "versionName '3.7.9'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.24 version bump mismatch: code={n1}, name={n2}")
GRADLE.write_text(s)

home = (J / "HomeWidgets.java").read_text()
manager = (J / "PbsManagerSettings.java").read_text()
brand = (J / "PbsBrandLogo.java").read_text()
main_text = main.read_text()
checks = {
    "widgets per row preference is bounded to 1..5": "PREF_WIDGETS_PER_ROW" in home and "Math.min(5" in home and "count > 5" in manager,
    "all five cards are reflowed into dynamic rows": all(x in home for x in ("allCards[3] = weatherCard", "allCards[4] = resourceCard", "perRow", "rowCount")),
    "dynamic layout releases legacy XML wrappers": "container.removeAllViews();" in home and "card.getParent()" in home,
    "TV read-back reports widgets_per_row": "widgets_per_row=" in manager,
    "PBS logo/company row is resilient without an image": "company label remains visible even if a custom/default image is unavailable" in brand,
    "PBS branding is installed exactly once": main_text.count("PbsBrandLogo.install(this, btnSettings);") == 1,
    "Wi-Fi SSID label is not suppressed by icon-only mode": "wifiIconOnly = false;" in main_text and "else makeIconOnly(btnWifi);" not in main_text,
    "Launcher 3.7.9": "versionCode 34" in GRADLE.read_text() and "3.7.9" in GRADLE.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.24 Launcher patch checks failed")
