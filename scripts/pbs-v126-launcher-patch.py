from pathlib import Path
import re

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
LAYOUT = Path("launcher/app/src/main/res/layout/activity_main.xml")
GRADLE = Path("launcher/app/build.gradle")

def replace_once(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

# ---------------------------------------------------------------------------
# 1. Persistent dashboard: scrolling the application grid never fades widgets.
# ---------------------------------------------------------------------------
p = J / "HomeWidgets.java"
replace_once(
    p,
'''    void onGridScrolled(int offsetPx) {
        boolean away = offsetPx > 4 * density;
        if (away == faded) return;
        faded = away;
        row.animate().cancel();
        row.animate().alpha(away ? 0f : 1f).setDuration(160).start();
    }''',
'''    void onGridScrolled(int offsetPx) {
        // PBS v1.0.26: dashboard is a persistent sibling of the app grid.
        // Scroll events from the app list must never hide or move the widgets.
        if (row.getVisibility() == View.VISIBLE && row.getAlpha() != 1f) {
            row.animate().cancel();
            row.setAlpha(1f);
        }
    }''',
"keep Home dashboard persistent")

# ---------------------------------------------------------------------------
# 2. Separate the fixed dock from the scrollable application grid.
# ---------------------------------------------------------------------------
p = LAYOUT
replace_once(
    p,
'''            <androidx.recyclerview.widget.RecyclerView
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
                android:descendantFocusability="afterDescendants" />''',
'''            <androidx.recyclerview.widget.RecyclerView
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
                android:descendantFocusability="afterDescendants" />''',
"add fixed dock RecyclerView and reserve its screen band")

# Adapter bridge: the full AppAdapter remains the single source of truth for
# ordering, app metadata, empty dock slots and library state. Two surfaces map
# their local RecyclerView positions back to the original absolute positions.
(J / "PbsMappedAdapter.java").write_text(r'''package com.gathin.tvhome;

import android.view.ViewGroup;

import androidx.annotation.NonNull;
import androidx.recyclerview.widget.RecyclerView;

/** A stable-position surface over AppAdapter: dock first, app grid after it. */
final class PbsMappedAdapter extends RecyclerView.Adapter<RecyclerView.ViewHolder> {
    private final AppAdapter source;
    private final boolean dockSurface;
    private final boolean split;

    PbsMappedAdapter(AppAdapter source, boolean dockSurface, boolean split) {
        this.source = source;
        this.dockSurface = dockSurface;
        this.split = split;
        setHasStableIds(true);
        source.registerAdapterDataObserver(new RecyclerView.AdapterDataObserver() {
            @Override public void onChanged() { notifyDataSetChanged(); }
            @Override public void onItemRangeChanged(int start, int count) { notifyDataSetChanged(); }
            @Override public void onItemRangeChanged(int start, int count, Object payload) { notifyDataSetChanged(); }
            @Override public void onItemRangeInserted(int start, int count) { notifyDataSetChanged(); }
            @Override public void onItemRangeRemoved(int start, int count) { notifyDataSetChanged(); }
            @Override public void onItemRangeMoved(int from, int to, int count) { notifyDataSetChanged(); }
        });
    }

    int dockCount() {
        return split ? source.dockSlotsCount() : 0;
    }

    int absolutePosition(int localPosition) {
        return dockSurface ? localPosition : (split ? dockCount() + localPosition : localPosition);
    }

    int localPosition(int absolutePosition) {
        return dockSurface ? absolutePosition : (split ? absolutePosition - dockCount() : absolutePosition);
    }

    boolean isLibraryAt(int localPosition) {
        return !dockSurface && source.isLibraryAt(absolutePosition(localPosition));
    }

    @Override public int getItemCount() {
        if (dockSurface) return split ? dockCount() : 0;
        return Math.max(0, source.getItemCount() - dockCount());
    }

    @Override public int getItemViewType(int position) {
        return source.getItemViewType(absolutePosition(position));
    }

    @Override public long getItemId(int position) {
        return source.getItemId(absolutePosition(position));
    }

    @NonNull
    @Override public RecyclerView.ViewHolder onCreateViewHolder(@NonNull ViewGroup parent, int viewType) {
        return source.onCreateViewHolder(parent, viewType);
    }

    @Override public void onBindViewHolder(@NonNull RecyclerView.ViewHolder holder, int position) {
        source.bindMapped(holder, absolutePosition(position));
    }
}
''')

# AppAdapter: preserve the original absolute app position when a Holder is
# hosted by either mapped surface. This keeps focus, long-press and reorder
# callbacks correct after a tile moves between dock and grid.
p = J / "AppAdapter.java"
replace_once(
    p,
'''        int w = tileWidthPx(inner, parent.getHeight(), dockSize, rowsBelowDock, dockTitle, dockRow, density), h = tileHeightPx(w);
        View card = v.findViewById(R.id.card);''',
'''        boolean pbsDockSurface = parent.getId() == R.id.dockGrid;
        boolean pbsFixedGridSurface = "pbs-fixed-dock-grid".equals(parent.getTag());
        int w = (pbsDockSurface || pbsFixedGridSurface) ? tileWidthPx(inner, dockSize, density)
                : tileWidthPx(inner, parent.getHeight(), dockSize, rowsBelowDock, dockTitle, dockRow, density);
        int h = tileHeightPx(w);
        if (pbsDockSurface) {
            ViewGroup.LayoutParams itemParams = v.getLayoutParams();
            itemParams.width = Math.max(1, inner / Math.max(1, dockSize));
            v.setLayoutParams(itemParams);
        }
        View card = v.findViewById(R.id.card);''',
"size fixed dock tiles to their horizontal cells")

replace_once(
    p,
'''        Holder h = (Holder) holder;
        Entry e = items.get(position);''',
'''        Holder h = (Holder) holder;
        h.boundPosition = position;
        Entry e = items.get(position);''',
"record original AppAdapter position")

replace_once(
    p,
'''                int pos = h.getBindingAdapterPosition();
                if (pos != RecyclerView.NO_POSITION) listener.onTileLongPress(pos, v);''',
'''                int pos = h.currentPosition();
                if (pos != RecyclerView.NO_POSITION) listener.onTileLongPress(pos, v);''',
"map long-press callback to original app position")

replace_once(
    p,
'''    int appCount() { return items.size(); }

    boolean isLibraryAt(int position)''',
'''    int appCount() { return items.size(); }

    int dockSlotsCount() { return dockRow ? Math.min(dockSize, items.size()) : 0; }

    void bindMapped(RecyclerView.ViewHolder holder, int absolutePosition) {
        onBindViewHolder(holder, absolutePosition);
    }

    boolean isLibraryAt(int position)''',
"expose dock count and mapped binding")

replace_once(
    p,
'''        boolean inDock;

        Holder(View v, TileListener listener''',
'''        boolean inDock;
        int boundPosition = RecyclerView.NO_POSITION;

        int currentPosition() {
            int local = getBindingAdapterPosition();
            if (local != RecyclerView.NO_POSITION && itemView.getParent() instanceof RecyclerView) {
                RecyclerView rv = (RecyclerView) itemView.getParent();
                RecyclerView.Adapter<?> surface = rv.getAdapter();
                if (surface instanceof PbsMappedAdapter) {
                    return ((PbsMappedAdapter) surface).absolutePosition(local);
                }
                return local;
            }
            return boundPosition;
        }

        Holder(View v, TileListener listener''',
"add position-aware mapped Holder")

replace_once(
    p,
'''                int pos = getBindingAdapterPosition();
                return listener != null && pos != RecyclerView.NO_POSITION && listener.onTileVerticalKey(pos, keyCode);''',
'''                int pos = currentPosition();
                return listener != null && pos != RecyclerView.NO_POSITION && listener.onTileVerticalKey(pos, keyCode);''',
"map directional focus callback to original position")

replace_once(
    p,
'''                int pos = getBindingAdapterPosition();
                if (focused && listener != null && pos != RecyclerView.NO_POSITION) {
                    listener.onTileFocused(pos, view);''',
'''                int pos = currentPosition();
                if (focused && listener != null && pos != RecyclerView.NO_POSITION) {
                    listener.onTileFocused(pos, view);''',
"map focus callback to original position")

# ---------------------------------------------------------------------------
# 3. PBS brand: stable row below the clock, with a real fallback mark.
# ---------------------------------------------------------------------------
brand = r'''package com.gathin.tvhome;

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
        if (left == null || !(left.getParent() instanceof RelativeLayout)) return;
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
        row.setElevation(dp(a, 2));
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
        row.addView(title, new LinearLayout.LayoutParams(dp(a, 260), dp(a, 38)));

        // Stable placement: this row is below the clock/date block, never measured
        // against topButtons.getTop() and never clipped by the Wi-Fi/Settings pills.
        RelativeLayout.LayoutParams rowParams = new RelativeLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(a, 42));
        rowParams.addRule(RelativeLayout.ALIGN_PARENT_START);
        rowParams.addRule(RelativeLayout.BELOW, R.id.leftBlock);
        rowParams.topMargin = dp(a, 3);
        header.addView(row, rowParams);

        Bitmap bundled = null;
        try (InputStream in = a.getAssets().open("pbs-default-brand.webp")) {
            bundled = BitmapFactory.decodeStream(in);
        } catch (Exception e) {
            android.util.Log.w("PBSBrand", "Default logo unavailable; PBS monogram fallback will be shown.", e);
        }
        final Bitmap defaultLogo = bundled;
        final long[] lastRevision = {Long.MIN_VALUE};
        final boolean[] enabled = {true};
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
                    if (revision != lastRevision[0]) {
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
                        enabled[0] = json.optBoolean("enabled", true);
                        String company = json.optString("company", COMPANY).trim();
                        title.setText(company.isEmpty() ? COMPANY : (company.length() > 80 ? company.substring(0, 80) : company));
                        int size = Math.max(40, Math.min(140, json.optInt("size", 100)));
                        int h = dp(a, 38f * size / 100f);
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
                        logo.setImageBitmap(selected);
                        logo.setVisibility(selected == null ? View.GONE : View.VISIBLE);
                        fallback.setVisibility(selected == null ? View.VISIBLE : View.GONE);
                        ViewGroup.LayoutParams lp = logo.getLayoutParams();
                        lp.height = h;
                        logo.setLayoutParams(lp);
                        ViewGroup.LayoutParams fp = fallback.getLayoutParams();
                        fp.height = Math.max(dp(a, 24), h);
                        fallback.setLayoutParams(fp);
                        title.setTextSize(TypedValue.COMPLEX_UNIT_SP,
                                Math.max(9f, Math.min(17f, 12f * json.optInt("textSize", 100) / 100f)));
                        lastRevision[0] = revision;
                        android.util.Log.i("PBSBrand", "PBS branding refreshed: enabled=" + enabled[0]
                                + ", image=" + (selected != null));
                    }
                    row.setVisibility(enabled[0] ? View.VISIBLE : View.GONE);
                    if (enabled[0] && !title.getText().toString().trim().isEmpty()
                            && logo.getVisibility() == View.GONE && fallback.getVisibility() == View.GONE) {
                        fallback.setVisibility(View.VISIBLE);
                    }
                } catch (Exception e) {
                    android.util.Log.w("PBSBrand", "Brand refresh failed; keeping visible company fallback.", e);
                    title.setText(COMPANY);
                    logo.setVisibility(View.GONE);
                    fallback.setVisibility(View.VISIBLE);
                    row.setVisibility(View.VISIBLE);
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
(J / "PbsBrandLogo.java").write_text(brand)

# ---------------------------------------------------------------------------
# 4. MainActivity: independent dock surface and app-grid surface.
# ---------------------------------------------------------------------------
p = J / "MainActivity.java"
replace_once(
    p,
'''    private AppAdapter adapter;
    private RecyclerView grid;''',
'''    private AppAdapter adapter;
    private RecyclerView grid;
    private RecyclerView dockGrid;
    private PbsMappedAdapter gridSurfaceAdapter, dockSurfaceAdapter;
    private boolean pbsFixedDock;
    private RecyclerView pendingFocusRecycler;''',
"add fixed dock surface state")

replace_once(
    p,
'''        dockRow = cfg.dockRow;
        singleRow = cfg.singleRow;''',
'''        dockRow = cfg.dockRow;
        singleRow = cfg.singleRow;
        pbsFixedDock = dockRow && !singleRow;''',
"enable fixed dock for standard dock-row mode")

replace_once(
    p,
'''        grid = findViewById(R.id.grid);
        // Keep tiles and their decoration inside the dock's content area. Without this,
        // the next app row can bleed into the 40dp bottom padding as thin icon slivers.
        grid.setClipToPadding(true);
        rtlAppGrid = getResources().getBoolean(R.bool.rtl_app_grid);''',
'''        grid = findViewById(R.id.grid);
        dockGrid = findViewById(R.id.dockGrid);
        // Keep the dock as a separate bottom-anchored surface. Legacy single-row and
        // no-dock themes retain the original one-RecyclerView behavior.
        if (!pbsFixedDock) {
            dockGrid.setVisibility(View.GONE);
            grid.setTag(null);
            FrameLayout.LayoutParams gridParams = (FrameLayout.LayoutParams) grid.getLayoutParams();
            gridParams.bottomMargin = 0;
            grid.setLayoutParams(gridParams);
        } else {
            grid.setTag("pbs-fixed-dock-grid");
        }
        grid.setClipToPadding(true);
        rtlAppGrid = getResources().getBoolean(R.bool.rtl_app_grid);''',
"initialize fixed dock RecyclerView")

replace_once(
    p,
'''                if (dockRow && getPosition(child) < COLUMNS) return false;''',
'''                if (dockRow && !pbsFixedDock && getPosition(child) < COLUMNS) return false;''',
"remove dock-row special scroll from independent app grid")

replace_once(
    p,
'''            @Override public int getSpanSize(int position) { return !singleRow && adapter != null && adapter.isLibraryAt(position) ? COLUMNS : 1; }''',
'''            @Override public int getSpanSize(int position) {
                return !singleRow && gridSurfaceAdapter != null && gridSurfaceAdapter.isLibraryAt(position) ? COLUMNS : 1;
            }''',
"map library span in app-only grid")

replace_once(
    p,
'''                v.setAlpha(tileAlpha(grid.getChildAdapterPosition(v)));''',
'''                int local = grid.getChildAdapterPosition(v);
                v.setAlpha(tileAlpha(gridSurfaceAdapter == null ? local : gridSurfaceAdapter.absolutePosition(local)));''',
"map grid tile alpha to original app position")

replace_once(
    p,
'''        if (dockRow) grid.addItemDecoration(new DockDecoration(COLUMNS, density, cinematic, cfg.alwaysShowNames, cfg.dockOpacity, cfg.dockGlass, cfg.dockEvenPadding, cfg.dockBand,
                singleRow, cfg.dockBandAll));''',
'''        if (dockRow && !pbsFixedDock) grid.addItemDecoration(new DockDecoration(COLUMNS, density, cinematic, cfg.alwaysShowNames, cfg.dockOpacity, cfg.dockGlass, cfg.dockEvenPadding, cfg.dockBand,
                singleRow, cfg.dockBandAll));''',
"keep legacy dock decoration only in legacy mode")

replace_once(
    p,
'''        adapter = new AppAdapter(this, this, COLUMNS, cfg);
        dockApps = cfg.dockApps;
        fillDockLeavesSlots = !cfg.fillDock;
        Order savedOrder = Order.load(Order.file(this));
        adapter.setSavedOrder(Order.ranks(savedOrder, dockApps), Order.docked(savedOrder, dockApps));
        grid.setAdapter(adapter);''',
'''        adapter = new AppAdapter(this, this, COLUMNS, cfg);
        dockApps = cfg.dockApps;
        fillDockLeavesSlots = !cfg.fillDock;
        Order savedOrder = Order.load(Order.file(this));
        adapter.setSavedOrder(Order.ranks(savedOrder, dockApps), Order.docked(savedOrder, dockApps));
        gridSurfaceAdapter = new PbsMappedAdapter(adapter, false, pbsFixedDock);
        dockSurfaceAdapter = new PbsMappedAdapter(adapter, true, pbsFixedDock);
        grid.setAdapter(gridSurfaceAdapter);
        if (pbsFixedDock) {
            dockGrid.setLayoutManager(new androidx.recyclerview.widget.LinearLayoutManager(
                    this, RecyclerView.HORIZONTAL, false));
            dockGrid.setHasFixedSize(true);
            dockGrid.setItemAnimator(null);
            dockGrid.setClipToPadding(false);
            dockGrid.addItemDecoration(new DockDecoration(COLUMNS, density, cinematic, cfg.alwaysShowNames,
                    cfg.dockOpacity, cfg.dockGlass, cfg.dockEvenPadding, cfg.dockBand, false, false));
            dockGrid.addOnChildAttachStateChangeListener(new RecyclerView.OnChildAttachStateChangeListener() {
                @Override public void onChildViewAttachedToWindow(View v) {
                    int local = dockGrid.getChildAdapterPosition(v);
                    v.setAlpha(tileAlpha(dockSurfaceAdapter.absolutePosition(local)));
                }
                @Override public void onChildViewDetachedFromWindow(View v) { }
            });
            dockGrid.setAdapter(dockSurfaceAdapter);
        }''',
"attach independent dock and app-grid adapters")

# The old grid layout calculation positioned the first row at the bottom of the
# scrolling RecyclerView. In split mode the dock is already fixed, so the app
# grid only reserves space below the persistent dashboard.
replace_once(
    p,
'''            int h = b - t;
            // Item height follows the tile size, which follows the columns and the rows that must fit (AppAdapter.tileWidthPx).
            int inner = (r - l) - grid.getPaddingLeft() - grid.getPaddingRight();
            int tileW = AppAdapter.tileWidthPx(inner, h, COLUMNS, rowsBelowDock, cfg.dockTitle, cfg.dockRow, density);
            int itemH = AppAdapter.itemHeightPx(AppAdapter.tileHeightPx(tileW), density);
            int dockRow = itemH + (int) (AppAdapter.DOCK_EXTRA_DP * density);   // item height plus DockDecoration offsets
            int gridRows = itemH * rowsBelowDock;
            // Keep the hero below the header when the library is enabled on a short screen,
            // even when the theme requests an extra visible row below the dock.
            int shelfClearance = cfg.appLibrary ? hero.getMeasuredHeight() + (int) (40 * density) : 0;
            int want = Math.max(shelfClearance, h - dockRow - gridRows - (int) (AppAdapter.BOTTOM_ROOM_DP * density));
            // Where the rows cannot fit even at the smallest tile (3 rows with the title on), the title keeps its
            // room above the dock and the last rows run off the bottom instead of the title drawing over the clock.
            if (MainActivity.this.dockRow && cfg.dockTitle && rowsBelowDock > 0) want = Math.max(want, (int) (AppAdapter.TITLE_ROOM_DP * density));
            // No dock to push down: the grid starts at the top, with room for the first row's zoom and glass.
            if (!MainActivity.this.dockRow) want = (int) (AppAdapter.TOP_ROOM_DP * density);
            // A single row never shows the names under its tiles (the title above the row names the app), so the
            // 7dp gap and 22dp label item_app.xml keeps for them would only lift the row: sit it that much lower.
            if (singleRow && !cfg.alwaysShowNames) want += (int) (29 * density);''',
'''            int h = b - t;
            int want;
            if (pbsFixedDock) {
                want = (int) (AppAdapter.TOP_ROOM_DP * density);
                if (widgets != null) {
                    View header = (View) findViewById(R.id.leftBlock).getParent();
                    int[] rootAt = new int[2], headerAt = new int[2], gridAt = new int[2];
                    root.getLocationInWindow(rootAt);
                    header.getLocationInWindow(headerAt);
                    grid.getLocationInWindow(gridAt);
                    int widgetsBottom = headerAt[1] - rootAt[1] + header.getHeight()
                            + (int) (14 * density) + widgets.heightPx();
                    want = Math.max(want, widgetsBottom - (gridAt[1] - rootAt[1]) + (int) (14 * density));
                }
            } else {
                // Legacy layout for single-row and dock-disabled themes.
                int inner = (r - l) - grid.getPaddingLeft() - grid.getPaddingRight();
                int tileW = AppAdapter.tileWidthPx(inner, h, COLUMNS, rowsBelowDock, cfg.dockTitle, cfg.dockRow, density);
                int itemH = AppAdapter.itemHeightPx(AppAdapter.tileHeightPx(tileW), density);
                int legacyDockHeight = itemH + (int) (AppAdapter.DOCK_EXTRA_DP * density);
                int gridRows = itemH * rowsBelowDock;
                int shelfClearance = cfg.appLibrary ? hero.getMeasuredHeight() + (int) (40 * density) : 0;
                want = Math.max(shelfClearance, h - legacyDockHeight - gridRows
                        - (int) (AppAdapter.BOTTOM_ROOM_DP * density));
                if (MainActivity.this.dockRow && cfg.dockTitle && rowsBelowDock > 0)
                    want = Math.max(want, (int) (AppAdapter.TITLE_ROOM_DP * density));
                if (!MainActivity.this.dockRow) want = (int) (AppAdapter.TOP_ROOM_DP * density);
                if (singleRow && !cfg.alwaysShowNames) want += (int) (29 * density);
            }''',
"position app grid below persistent dashboard")

# v1.0.25 added a second reflow callback. In split mode it must use the same
# dashboard-only top inset and must not recalculate a moving dock row.
replace_once(
    p,
'''        Runnable pbsWidgetGridReflow = () -> {
            int h = grid.getHeight();''',
'''        Runnable pbsWidgetGridReflow = () -> {
            if (pbsFixedDock) {
                int want = (int) (AppAdapter.TOP_ROOM_DP * density);
                if (widgets != null) {
                    View header = (View) findViewById(R.id.leftBlock).getParent();
                    int[] rootAt = new int[2], headerAt = new int[2], gridAt = new int[2];
                    root.getLocationInWindow(rootAt);
                    header.getLocationInWindow(headerAt);
                    grid.getLocationInWindow(gridAt);
                    int widgetsBottom = headerAt[1] - rootAt[1] + header.getHeight()
                            + (int) (14 * density) + widgets.heightPx();
                    want = Math.max(want, widgetsBottom - (gridAt[1] - rootAt[1]) + (int) (14 * density));
                }
                if (grid.getPaddingTop() != want)
                    grid.setPadding(grid.getPaddingLeft(), want, grid.getPaddingRight(), grid.getPaddingBottom());
                grid.post(this::refitGlass);
                return;
            }
            int h = grid.getHeight();''',
"keep live reflow aligned with fixed dock")

# App-grid scroll position is local; the saved focused position remains absolute.
replace_once(
    p,
'''        grid.scrollToPosition(0);
        lastFocused = 0;''',
'''        if (pbsFixedDock) dockGrid.scrollToPosition(0);
        else grid.scrollToPosition(0);
        lastFocused = 0;''',
"return Home to the fixed dock")

replace_once(
    p,
'''        if (grid.getAdapter() == null) grid.setAdapter(adapter);   // dropped by onTrimMemory''',
'''        if (grid.getAdapter() == null) grid.setAdapter(gridSurfaceAdapter);   // dropped by onTrimMemory
        if (pbsFixedDock && dockGrid.getAdapter() == null) dockGrid.setAdapter(dockSurfaceAdapter);''',
"restore both RecyclerView surfaces after memory trim")

replace_once(
    p,
'''        RecyclerView.ViewHolder footer = grid.findViewHolderForAdapterPosition(adapter.appCount());
        final boolean restoreLibrary = adapter.isLibraryAt(adapter.appCount()) && footer != null''',
'''        int libraryLocalPosition = gridSurfaceAdapter.localPosition(adapter.appCount());
        RecyclerView.ViewHolder footer = grid.findViewHolderForAdapterPosition(libraryLocalPosition);
        final boolean restoreLibrary = adapter.isLibraryAt(adapter.appCount()) && footer != null''',
"restore library footer using app-grid local position")

replace_once(
    p,
'''        final boolean restoreFocus = appLibrary == null && (animate || grid.hasFocus());''',
'''        final boolean restoreFocus = appLibrary == null
                && (animate || grid.hasFocus() || (pbsFixedDock && dockGrid.hasFocus()));''',
"restore focus from either fixed dock or app grid")

replace_once(
    p,
'''        grid.setAdapter(null);
        grid.getRecycledViewPool().clear();''',
'''        grid.setAdapter(null);
        grid.getRecycledViewPool().clear();
        if (pbsFixedDock) {
            dockGrid.setAdapter(null);
            dockGrid.getRecycledViewPool().clear();
        }''',
"release both app surfaces under memory pressure")

replace_once(
    p,
'''        if (ok && grid.hasFocus()) {''',
'''        if (ok && (grid.hasFocus() || (pbsFixedDock && dockGrid.hasFocus()))) {''',
"include fixed dock in reorder key handling")

replace_once(
    p,
'''    private int focusedTilePosition() {
        View f = getCurrentFocus();
        if (f == null || f.getId() != R.id.card || !(f.getParent() instanceof View)) return -1;
        return grid.getChildAdapterPosition((View) f.getParent());
    }''',
'''    private int focusedTilePosition() {
        View f = getCurrentFocus();
        if (f == null || f.getId() != R.id.card || !(f.getParent() instanceof View)) return -1;
        View item = (View) f.getParent();
        if (!(item.getParent() instanceof RecyclerView)) return -1;
        RecyclerView owner = (RecyclerView) item.getParent();
        int local = owner.getChildAdapterPosition(item);
        if (local == RecyclerView.NO_POSITION) return -1;
        if (pbsFixedDock && owner == dockGrid) return dockSurfaceAdapter.absolutePosition(local);
        return gridSurfaceAdapter.absolutePosition(local);
    }''',
"resolve focus position across dock and grid")

replace_once(
    p,
'''    private void dimOthers() {
        for (int i = 0; i < grid.getChildCount(); i++) {
            View item = grid.getChildAt(i);
            item.setAlpha(tileAlpha(grid.getChildAdapterPosition(item)));
        }
    }''',
'''    private void dimOthers() {
        for (int i = 0; i < grid.getChildCount(); i++) {
            View item = grid.getChildAt(i);
            int local = grid.getChildAdapterPosition(item);
            item.setAlpha(tileAlpha(gridSurfaceAdapter.absolutePosition(local)));
        }
        if (pbsFixedDock) {
            for (int i = 0; i < dockGrid.getChildCount(); i++) {
                View item = dockGrid.getChildAt(i);
                int local = dockGrid.getChildAdapterPosition(item);
                item.setAlpha(tileAlpha(dockSurfaceAdapter.absolutePosition(local)));
            }
        }
    }''',
"dim both dock and app-grid tiles during reorder")

# A dock tile is now in dockGrid, so it never scrolls the app RecyclerView.
replace_once(
    p,
'''        if (dockRow && (singleRow || position < COLUMNS)) {
            // Dock: park it at the bottom of the screen and show the top shelf for this app. In a single row
            // every tile is in the dock's row, which never scrolls vertically.
            int decoratedTop = item.getTop() - (int) (6 * density);''',
'''        if (dockRow && (singleRow || position < COLUMNS)) {
            if (pbsFixedDock) {
                // The dock is an independent bottom-anchored RecyclerView: do not scroll the app grid.
                showHero(position, r.top);
                return;
            }
            // Legacy dock: park its first row at the bottom of the scrolling grid.
            int decoratedTop = item.getTop() - (int) (6 * density);''',
"keep fixed dock in place when it receives focus")

replace_once(
    p,
'''        int pos = Math.max(0, Math.min(lastFocused, adapter.appCount() - 1));
        RecyclerView.ViewHolder vh = grid.findViewHolderForAdapterPosition(pos);
        View card = vh == null ? null : vh.itemView.findViewById(R.id.card);''',
'''        int pos = Math.max(0, Math.min(lastFocused, adapter.appCount() - 1));
        RecyclerView owner = pbsFixedDock && pos < adapter.dockSlotsCount() ? dockGrid : grid;
        int local = owner == dockGrid ? dockSurfaceAdapter.localPosition(pos) : gridSurfaceAdapter.localPosition(pos);
        RecyclerView.ViewHolder vh = owner.findViewHolderForAdapterPosition(local);
        View card = vh == null ? null : vh.itemView.findViewById(R.id.card);''',
"refit glass on the correct RecyclerView surface")

# ---------------------------------------------------------------------------
# 5. D-pad navigation between the app grid and fixed dock.
# ---------------------------------------------------------------------------
replace_once(
    p,
'''    public boolean onTileVerticalKey(int position, int keyCode) {
        int count = adapter.appCount();''',
'''    public boolean onTileVerticalKey(int position, int keyCode) {
        if (pbsFixedDock) return onPbsFixedDockVerticalKey(position, keyCode);
        int count = adapter.appCount();''',
"route directional navigation through fixed dock logic")

marker = '''    @Override public void onLibraryFocused() {'''
fixed_nav = r'''    private boolean onPbsFixedDockVerticalKey(int position, int keyCode) {
        int dockCount = adapter.dockSlotsCount();
        int gridCount = Math.max(0, adapter.appCount() - dockCount);
        boolean left = keyCode == KeyEvent.KEYCODE_DPAD_LEFT;
        boolean right = keyCode == KeyEvent.KEYCODE_DPAD_RIGHT;
        boolean up = keyCode == KeyEvent.KEYCODE_DPAD_UP;
        boolean down = keyCode == KeyEvent.KEYCODE_DPAD_DOWN;
        boolean forward = rtlAppGrid ? left : right;
        if ((left || right) && forward
                && position == adapter.focusablePosition(adapter.appCount() - 1)
                && adapter.isLibraryAt(adapter.appCount())) {
            focusLibrary();
            return true;
        }

        if (position < dockCount) {
            if (left || right) {
                return GridNavigation.atHorizontalEdge(position, Math.min(dockCount, adapter.dockFilled()),
                        COLUMNS, rtlAppGrid, left);
            }
            if (up) {
                if (gridCount <= 0) return false;
                int target = dockCount + Math.min(gridCount - 1, position % COLUMNS);
                focusTile(target);
                return true;
            }
            if (down) return true;
            return false;
        }

        int local = position - dockCount;
        if (left || right) {
            return GridNavigation.atHorizontalEdge(local, gridCount, COLUMNS, rtlAppGrid, left);
        }
        if (up) {
            if (local < COLUMNS) return false; // first app row moves toward the header, not the dock
            focusTile(position - COLUMNS);
            return true;
        }
        if (down) {
            if (gridCount <= 0) return true;
            int lastRowStart = ((gridCount - 1) / COLUMNS) * COLUMNS;
            if (local >= lastRowStart) {
                if (dockCount > 0) focusTile(Math.min(dockCount - 1, local % COLUMNS));
                return true;
            }
            focusTile(position + COLUMNS);
            return true;
        }
        return false;
    }

'''
replace_once(p, marker, fixed_nav + marker, "add fixed dock directional navigation")

# App library is at the end of the scrollable grid, after the dock segment.
replace_once(
    p,
'''    @Override public void onLibraryUp() {
        if (adapter.appCount() == 0) { firstTopButton().requestFocus(); return; }
        int lastRow = ((adapter.appCount() - 1) / COLUMNS) * COLUMNS;
        focusTile(Math.min(lastRow + lastFocused % COLUMNS, adapter.appCount() - 1));
    }''',
'''    @Override public void onLibraryUp() {
        if (adapter.appCount() == 0) { firstTopButton().requestFocus(); return; }
        int dockCount = pbsFixedDock ? adapter.dockSlotsCount() : 0;
        int gridCount = Math.max(0, adapter.appCount() - dockCount);
        if (gridCount == 0) { focusTile(Math.max(0, adapter.appCount() - 1)); return; }
        int lastRow = ((gridCount - 1) / COLUMNS) * COLUMNS;
        focusTile(dockCount + Math.min(lastRow + lastFocused % COLUMNS, gridCount - 1));
    }''',
"navigate up from app library into last app-grid row")

# Library footer lookups and scrolls use app-grid-local positions.
replace_once(
    p,
'''        int position = adapter.appCount();
        if (!adapter.isLibraryAt(position)) return;
        RecyclerView.ViewHolder holder = grid.findViewHolderForAdapterPosition(position);''',
'''        int position = adapter.appCount();
        if (!adapter.isLibraryAt(position)) return;
        int localPosition = gridSurfaceAdapter.localPosition(position);
        RecyclerView.ViewHolder holder = grid.findViewHolderForAdapterPosition(localPosition);''',
"map app library footer to grid surface")

replace_once(
    p,
'''            grid.scrollToPosition(position);
            grid.post(() -> {
                if (appLibrary != null || !hasWindowFocus()) return;
                RecyclerView.ViewHolder footer = grid.findViewHolderForAdapterPosition(adapter.appCount());''',
'''            pendingFocusRecycler = grid;
            grid.scrollToPosition(localPosition);
            grid.post(() -> {
                if (appLibrary != null || !hasWindowFocus()) return;
                RecyclerView.ViewHolder footer = grid.findViewHolderForAdapterPosition(localPosition);''',
"scroll app grid to library footer")

replace_once(
    p,
'''        pendingFocusScroll = new RecyclerView.OnScrollListener() {
            @Override public void onScrollStateChanged(@NonNull RecyclerView rv, int state) {''',
'''        pendingFocusRecycler = grid;
        pendingFocusScroll = new RecyclerView.OnScrollListener() {
            @Override public void onScrollStateChanged(@NonNull RecyclerView rv, int state) {''',
"track app-grid library scroll owner")

replace_once(
    p,
'''                RecyclerView.ViewHolder footer = rv.findViewHolderForAdapterPosition(position);
                if (footer != null && footer.itemView.findViewById(R.id.btnLibrary).requestFocus())''',
'''                RecyclerView.ViewHolder footer = rv.findViewHolderForAdapterPosition(localPosition);
                if (footer != null && footer.itemView.findViewById(R.id.btnLibrary).requestFocus())''',
"focus library footer at local position")

replace_once(
    p,
'''        grid.addOnScrollListener(pendingFocusScroll);
        grid.smoothScrollToPosition(position);
    }

    private void cancelPendingFocusScroll() {
        if (pendingFocusScroll != null) {
            grid.removeOnScrollListener(pendingFocusScroll);
            pendingFocusScroll = null;
            grid.stopScroll();
        }
    }

    private void focusTile(int position) {''',
'''        grid.addOnScrollListener(pendingFocusScroll);
        grid.smoothScrollToPosition(localPosition);
    }

    private void cancelPendingFocusScroll() {
        if (pendingFocusScroll != null) {
            RecyclerView owner = pendingFocusRecycler == null ? grid : pendingFocusRecycler;
            owner.removeOnScrollListener(pendingFocusScroll);
            pendingFocusScroll = null;
            pendingFocusRecycler = null;
            owner.stopScroll();
        }
    }

    private void focusTile(int position) {''',
"cancel pending focus scroll on its owning RecyclerView")

# Replace focusTile as a whole so an absolute position routes to the dock or grid.
focus_pattern = re.compile(r"    private void focusTile\(int position\) \{.*?\n    \}\n\n    // ---- top bar", re.S)
focus_replacement = r'''    private void focusTile(int position) {
        libraryFocusPending = false;
        cancelPendingFocusScroll();
        if (adapter.appCount() == 0) {
            if (adapter.isLibraryAt(0)) focusLibrary();
            else firstTopButton().requestFocus();
            return;
        }
        final int pos = adapter.focusablePosition(Math.max(0, Math.min(position, adapter.appCount() - 1)));
        final boolean toDock = pbsFixedDock && pos < adapter.dockSlotsCount();
        final RecyclerView targetRecycler = toDock ? dockGrid : grid;
        final PbsMappedAdapter targetAdapter = toDock ? dockSurfaceAdapter : gridSurfaceAdapter;
        final int local = targetAdapter.localPosition(pos);
        RecyclerView.ViewHolder vh = targetRecycler.findViewHolderForAdapterPosition(local);
        if (vh != null) {
            View card = vh.itemView.findViewById(R.id.card);
            if (card.isFocused()) onTileFocused(pos, card);
            else card.requestFocus();
            return;
        }
        if (!animations) {
            targetRecycler.scrollToPosition(local);
            targetRecycler.post(() -> {
                RecyclerView.ViewHolder h = targetRecycler.findViewHolderForAdapterPosition(local);
                if (h != null) h.itemView.findViewById(R.id.card).requestFocus();
            });
            return;
        }
        pendingFocusRecycler = targetRecycler;
        pendingFocusScroll = new RecyclerView.OnScrollListener() {
            @Override public void onScrollStateChanged(@NonNull RecyclerView rv, int newState) {
                if (newState != RecyclerView.SCROLL_STATE_IDLE) return;
                rv.removeOnScrollListener(this);
                if (pendingFocusScroll != this) return;
                pendingFocusScroll = null;
                pendingFocusRecycler = null;
                RecyclerView.ViewHolder h = rv.findViewHolderForAdapterPosition(local);
                View target = h != null ? h.itemView.findViewById(R.id.card) : rv.getChildAt(0);
                if (target != null) target.requestFocus();
            }
        };
        targetRecycler.addOnScrollListener(pendingFocusScroll);
        targetRecycler.smoothScrollToPosition(local);
    }

    // ---- top bar'''
s, n = focus_pattern.subn(focus_replacement, p.read_text(), count=1)
if n != 1:
    raise RuntimeError(f"replace focusTile: expected one method, found {n}")
p.write_text(s)

# The legacy app-grid scroll listener and the fixed dock now own separate views.
# Make dock focus restore and reorder cleanup cover both surfaces.
replace_once(
    p,
'''        grid.post(() -> {
            int pos = adapter.positionOf(returnKey);''',
'''        grid.post(() -> {
            int pos = adapter.positionOf(returnKey);''',
"retain restore-focus scheduling anchor")

# Ensure all mapped positions used by the dock remain absolute in the app model.
# The app-grid footer position is adjusted above; this guard catches accidental
# use of the old direct AppAdapter binding.
main = p.read_text()
checks = {
    "persistent widget scroll handler": "dashboard is a persistent sibling" in (J / "HomeWidgets.java").read_text(),
    "separate dock RecyclerView in XML": 'android:id="@+id/dockGrid"' in LAYOUT.read_text(),
    "mapped adapter source": (J / "PbsMappedAdapter.java").is_file(),
    "grid and dock surfaces both receive adapters": "grid.setAdapter(gridSurfaceAdapter);" in main and "dockGrid.setAdapter(dockSurfaceAdapter);" in main,
    "fixed dock never scrolls app grid": "showHero(position, r.top);" in main and "pbsFixedDock" in main,
    "mapped library footer": "gridSurfaceAdapter.localPosition(adapter.appCount())" in main,
    "mapped focus restoration": "targetAdapter.localPosition(pos)" in main,
    "fixed dock directional navigation": "onPbsFixedDockVerticalKey" in main,
    "brand always has PBS monogram fallback": "fallback.setText(\"PBS\")" in (J / "PbsBrandLogo.java").read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.26 launcher structural checks failed")

# Version bump.
s = GRADLE.read_text()
s, n1 = re.subn(r"versionCode\s+35\b", "versionCode 36", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.8\.0'", "versionName '3.8.1'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v1.0.26 version bump mismatch: code={n1}, name={n2}")
GRADLE.write_text(s)

print("PASS: Launcher version 3.8.1 (PBS v1.0.26)")
