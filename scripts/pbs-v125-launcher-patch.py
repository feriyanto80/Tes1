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
# 1. Make the dynamic widget rows self-healing and explicitly vertical.
# ---------------------------------------------------------------------------
p = J / "HomeWidgets.java"
edit(p,
'''        row.setVisibility(View.VISIBLE);
    }''',
'''        row.setVisibility(View.VISIBLE);
        // A width change (resolution, overscan, display scaling) must rebuild
        // card widths even when the selected number of rows did not change.
        row.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> {
            if ((r - l) != (or - ol)) row.post(this::arrangeCards);
        });
    }''',
"reflow widget cards when TV row width changes")

edit(p,
'''    private String lastStyleKey = "";
    private String lastArrangementKey = "";

    /**
     * Rebuild the Home dashboard''',
'''    private String lastStyleKey = "";
    private String lastArrangementKey = "";

    private boolean arrangementIntact(android.widget.LinearLayout container,
                                       java.util.List<View> visible, int perRow) {
        int rows = (visible.size() + perRow - 1) / perRow;
        if (container.getOrientation() != android.widget.LinearLayout.VERTICAL
                || container.getChildCount() != rows) return false;
        for (int rowIndex = 0; rowIndex < rows; rowIndex++) {
            View child = container.getChildAt(rowIndex);
            if (!(child instanceof android.widget.LinearLayout)) return false;
            android.widget.LinearLayout line = (android.widget.LinearLayout) child;
            int start = rowIndex * perRow;
            int expected = Math.min(perRow, visible.size() - start);
            if (line.getOrientation() != android.widget.LinearLayout.HORIZONTAL
                    || line.getChildCount() != expected) return false;
            for (int column = 0; column < expected; column++) {
                View card = visible.get(start + column);
                if (line.getChildAt(column) != card || card.getVisibility() != View.VISIBLE) return false;
            }
        }
        return true;
    }

    /**
     * Rebuild the Home dashboard''',
"add widget arrangement integrity check")

edit(p,
'''        android.widget.LinearLayout container = (android.widget.LinearLayout) row;
        String order = orderOf(prefs);''',
'''        android.widget.LinearLayout container = (android.widget.LinearLayout) row;
        container.setOrientation(android.widget.LinearLayout.VERTICAL);
        container.setGravity(android.view.Gravity.START | android.view.Gravity.TOP);
        container.setClipChildren(false);
        container.setClipToPadding(false);
        String order = orderOf(prefs);''',
"enforce vertical widget row container")

edit(p,
'''        if (layoutKey.equals(lastArrangementKey) && container.getChildCount() == rowCount) return;''',
'''        if (layoutKey.equals(lastArrangementKey) && arrangementIntact(container, visible, perRow)) return;''',
"rebuild rows when a card has disappeared")

# ---------------------------------------------------------------------------
# 2. Restore the PBS brand row inside the measured header, not ABOVE a
#    wrap_content topButtons view. The previous ABOVE rule clipped it at the
#    header boundary; reserve real header height like the known-good v3.7.3.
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
        View left = a.findViewById(R.id.leftBlock);
        if (settings == null || buttons == null || left == null
                || !(buttons.getParent() instanceof RelativeLayout)) return;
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
        row.setElevation(dp(a, 4));
        row.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);

        TextView title = new TextView(a);
        title.setSingleLine(true);
        title.setMaxLines(1);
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
                new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f);
        titleParams.setMarginEnd(dp(a, 7));
        row.addView(title, titleParams);
        row.addView(logo, new LinearLayout.LayoutParams(1, 1));

        // Anchor to the measured header's top edge. Do not use ABOVE topButtons:
        // RelativeLayout does not reserve wrap_content height for that dependency.
        RelativeLayout.LayoutParams rowParams = new RelativeLayout.LayoutParams(1, 1);
        rowParams.addRule(RelativeLayout.ALIGN_PARENT_TOP);
        rowParams.addRule(RelativeLayout.ALIGN_PARENT_END);
        header.addView(row, rowParams);
        row.setVisibility(View.GONE);

        Bitmap defaultLogo = null;
        try (InputStream in = a.getAssets().open("pbs-default-brand.webp")) {
            defaultLogo = BitmapFactory.decodeStream(in);
        } catch (Exception e) {
            android.util.Log.w("PBSBrand", "Embedded PBS logo unavailable; company name fallback remains enabled.", e);
        }
        final Bitmap bundled = defaultLogo;
        final long[] lastRevision = {Long.MIN_VALUE};
        final int[] logoScale = {100};
        final int[] textScale = {100};
        final boolean[] enabled = {true};
        final Bitmap[] chosen = {bundled};
        final String[] company = {COMPANY};
        final int originalLeftMinHeight = left.getMinimumHeight();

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
                        if (left.getMinimumHeight() != originalLeftMinHeight) {
                            left.setMinimumHeight(originalLeftMinHeight);
                            header.requestLayout();
                        }
                    } else {
                        title.setText(company[0]);
                        int gap = dp(a, 5);
                        int wanted = dp(a, 40f * logoScale[0] / 100f);
                        int free = buttons.getTop() - gap;

                        // Expand the clock/header block when it has no room above the Wi-Fi/Settings row.
                        // Re-run after layout so the logo is measured at its real available height.
                        if (free < wanted) {
                            int min = Math.min(dp(a, 112), Math.max(originalLeftMinHeight,
                                    buttons.getHeight() + wanted + gap + dp(a, 6)));
                            if (left.getMinimumHeight() != min) {
                                left.setMinimumHeight(min);
                                header.requestLayout();
                                header.postDelayed(this, 100);
                                return;
                            }
                        }

                        int h = Math.min(wanted, Math.max(0, free));
                        if (h >= dp(a, 12) && header.getWidth() > 0) {
                            Bitmap selected = chosen[0];
                            int iw = selected != null && selected.getHeight() > 0
                                    ? Math.min(Math.round(h * selected.getWidth() / (float) selected.getHeight()), dp(a, 92))
                                    : 0;
                            int max = Math.min(header.getWidth() * 45 / 100,
                                    Math.max(buttons.getWidth(), dp(a, 240)));
                            int w = Math.max(iw + dp(a, 8), Math.min(max, dp(a, 310)));

                            ViewGroup.LayoutParams rowLp = row.getLayoutParams();
                            if (rowLp.width != w || rowLp.height != h) {
                                rowLp.width = w;
                                rowLp.height = h;
                                row.setLayoutParams(rowLp);
                            }
                            ViewGroup.LayoutParams logoLp = logo.getLayoutParams();
                            if (logoLp.width != iw || logoLp.height != h) {
                                logoLp.width = iw;
                                logoLp.height = h;
                                logo.setLayoutParams(logoLp);
                            }

                            float textSp = Math.max(9f, Math.min(17f, 12f * textScale[0] / 100f));
                            title.setTextSize(TypedValue.COMPLEX_UNIT_SP, textSp);
                            title.setMaxWidth(Math.max(dp(a, 80), w - iw - dp(a, 8)));
                            if (selected != null && iw > 0) {
                                logo.setImageBitmap(selected);
                                logo.setVisibility(View.VISIBLE);
                            } else {
                                logo.setImageDrawable(null);
                                logo.setVisibility(View.GONE);
                            }
                            row.setVisibility(company[0].isEmpty() && selected == null ? View.GONE : View.VISIBLE);
                            android.util.Log.i("PBSBrand", "Brand layout: headerH=" + header.getHeight()
                                    + ", buttonsTop=" + buttons.getTop() + ", logoH=" + h + ", rowW=" + w);
                        } else {
                            title.setText(company[0]);
                            row.setVisibility(View.VISIBLE);
                        }
                    }
                } catch (Exception e) {
                    android.util.Log.w("PBSBrand", "Brand refresh failed; company fallback retained.", e);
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

# ---------------------------------------------------------------------------
# 3. Recalculate the dock's grid padding whenever the dashboard or header
#    changes height. This prevents the grid/dock from covering row two after
#    the Manager changes from five columns to three columns.
# ---------------------------------------------------------------------------
p = J / "MainActivity.java"
edit(p,
'''        grid = findViewById(R.id.grid);
        rtlAppGrid = getResources().getBoolean(R.bool.rtl_app_grid);''',
'''        grid = findViewById(R.id.grid);
        // Keep tiles and their decoration inside the dock's content area. Without this,
        // the next app row can bleed into the 40dp bottom padding as thin icon slivers.
        grid.setClipToPadding(true);
        rtlAppGrid = getResources().getBoolean(R.bool.rtl_app_grid);''',
"clip app tiles below dock")

reflow = r'''        // PBS: the widget row is a sibling overlay, not part of the grid's measured parent.
        // Recompute dock padding when its height or the measured header changes.
        Runnable pbsWidgetGridReflow = () -> {
            int h = grid.getHeight();
            int width = grid.getWidth();
            if (h <= 0 || width <= 0) return;
            int inner = width - grid.getPaddingLeft() - grid.getPaddingRight();
            int tileW = AppAdapter.tileWidthPx(inner, h, COLUMNS, rowsBelowDock,
                    cfg.dockTitle, cfg.dockRow, density);
            int itemH = AppAdapter.itemHeightPx(AppAdapter.tileHeightPx(tileW), density);
            int dockHeight = itemH + (int) (AppAdapter.DOCK_EXTRA_DP * density);
            int gridRows = itemH * rowsBelowDock;
            int shelfClearance = cfg.appLibrary ? hero.getMeasuredHeight() + (int) (40 * density) : 0;
            int want = Math.max(shelfClearance,
                    h - dockHeight - gridRows - (int) (AppAdapter.BOTTOM_ROOM_DP * density));
            if (MainActivity.this.dockRow && cfg.dockTitle && rowsBelowDock > 0)
                want = Math.max(want, (int) (AppAdapter.TITLE_ROOM_DP * density));
            if (!MainActivity.this.dockRow) want = (int) (AppAdapter.TOP_ROOM_DP * density);
            if (singleRow && !cfg.alwaysShowNames) want += (int) (29 * density);

            if (widgets != null && MainActivity.this.dockRow) {
                View header = (View) findViewById(R.id.leftBlock).getParent();
                int[] rootAt = new int[2], headerAt = new int[2], gridAt = new int[2];
                root.getLocationInWindow(rootAt);
                header.getLocationInWindow(headerAt);
                grid.getLocationInWindow(gridAt);
                int widgetsBottom = headerAt[1] - rootAt[1] + header.getHeight()
                        + (int) (14 * density) + widgets.heightPx();
                int shelf = cfg.dockTitle
                        ? Math.max(hero.getMeasuredHeight(), (int) (56 * density)) : 0;
                want = Math.max(want,
                        widgetsBottom - (gridAt[1] - rootAt[1]) + shelf + (int) (50 * density));
            }

            if (grid.getPaddingTop() != want) {
                grid.setPadding(grid.getPaddingLeft(), want, grid.getPaddingRight(), grid.getPaddingBottom());
                if (singleRow) grid.post(() -> {
                    grid.getViewTreeObserver().addOnGlobalLayoutListener(new ViewTreeObserver.OnGlobalLayoutListener() {
                        @Override public void onGlobalLayout() {
                            grid.getViewTreeObserver().removeOnGlobalLayoutListener(this);
                            int pos = Math.max(0, Math.min(lastFocused, adapter.appCount() - 1));
                            RecyclerView.ViewHolder vh = grid.findViewHolderForAdapterPosition(pos);
                            View card = vh == null ? null : vh.itemView.findViewById(R.id.card);
                            if (card != null && card.isFocused()) onTileFocused(pos, card);
                        }
                    });
                    grid.requestLayout();
                });
            }
            grid.post(this::refitGlass);
        };
        if (widgets != null) {
            View widgetRowForReflow = findViewById(R.id.widgetRow);
            View widgetHeaderForReflow = (View) findViewById(R.id.leftBlock).getParent();
            widgetRowForReflow.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> {
                if (t != ot || b != ob) grid.post(pbsWidgetGridReflow);
            });
            widgetHeaderForReflow.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> {
                widgets.placeUnder(widgetHeaderForReflow, root);
                grid.post(pbsWidgetGridReflow);
            });
            root.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) ->
                    grid.post(pbsWidgetGridReflow));
            grid.post(pbsWidgetGridReflow);
        }

'''
anchor = "        // Keep the glass glued to its tile while the grid scrolls."
edit(p, anchor, reflow + anchor, "add live widget-to-dock layout reflow")

# ---------------------------------------------------------------------------
# 4. Version bump and regression assertions.
# ---------------------------------------------------------------------------
s = GRADLE.read_text()
s, n1 = re.subn(r"versionCode\s+34\b", "versionCode 35", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.7\.9'", "versionName '3.8.0'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.25 version bump mismatch: code={n1}, name={n2}")
GRADLE.write_text(s)

home = (J / "HomeWidgets.java").read_text()
main_text = p.read_text()
brand = (J / "PbsBrandLogo.java").read_text()
checks = {
    "widget container is explicitly vertical": "container.setOrientation(android.widget.LinearLayout.VERTICAL);" in home,
    "widget row cache validates every card parent and child": "arrangementIntact(container, visible, perRow)" in home,
    "widget widths rebuild after resolution changes": "row.post(this::arrangeCards);" in home,
    "grid padding is recalculated on widget and header layout changes": "pbsWidgetGridReflow" in main_text and "widgetRowForReflow.addOnLayoutChangeListener" in main_text,
    "bottom app rows are clipped to RecyclerView padding": "grid.setClipToPadding(true);" in main_text,
    "PBS brand is anchored to header top, not ABOVE topButtons": "rowParams.addRule(RelativeLayout.ALIGN_PARENT_TOP);" in brand and "rowParams.addRule(RelativeLayout.ABOVE" not in brand,
    "PBS header reserves real space for logo and company name": "left.setMinimumHeight(min);" in brand and "buttons.getTop() - gap" in brand,
    "PBS brand remains visible when image is missing": "company fallback retained" in brand,
    "Launcher 3.8.0": "versionCode 35" in GRADLE.read_text() and "3.8.0" in GRADLE.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.25 Launcher patch checks failed")
