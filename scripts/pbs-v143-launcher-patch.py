from pathlib import Path

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
R = Path("launcher/app/src/main/res")

def edit(path, old, new, label):
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

# Netflix: do not attach posters to Top 10 titles by array position. The HTML
# image sequence can contain unrelated campaign artwork; title-page og:image
# and exact title matches are the only accepted associations.
p = J / "HomeWidgets.java"
s = p.read_text()
old = """                    // Both official Tudum lists are rank ordered. Use positional
                    // fallback only when their lengths match, avoiding article art.
                    if (match == null && parsed.size() == weekly.size() && i < parsed.size())
                        match = parsed.get(i);"""
new = """                    // Never pair posters by array position: the HTML image sequence
                    // can contain unrelated artwork. The title-page og:image lookup is authoritative."""
edit(p, old, new, "remove unsafe positional Netflix artwork pairing")
edit(p, 'netflixRank.setText("#" + entry.rank);',
     'netflixRank.setText(String.format(Locale.US, "%02d", entry.rank));',
     "Netflix two-digit rank overlay")

# Full-bleed Netflix artwork. Keep the existing card dimensions and rotation
# lifecycle, but render the actual official title artwork as the card surface.
netflix_xml = r'''<?xml version="1.0" encoding="utf-8"?>
<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/netflixCard"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_card_bg"
    android:clipChildren="true"
    android:clipToPadding="true"
    android:clipToOutline="true">

    <ImageView
        android:id="@+id/netflixPoster"
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:scaleType="centerCrop"
        android:contentDescription="Artwork film Netflix Top 10 Indonesia" />

    <View
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:background="@drawable/netflix_artwork_scrim" />

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_gravity="top"
        android:gravity="center_vertical"
        android:orientation="horizontal"
        android:paddingStart="12dp"
        android:paddingTop="8dp"
        android:paddingEnd="12dp">

        <TextView
            android:id="@+id/netflixRank"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:text="07"
            android:textColor="#FFFFFFFF"
            android:textSize="42sp"
            android:fontFamily="sans-serif-light"
            android:shadowColor="#CC000000"
            android:shadowDx="0"
            android:shadowDy="2"
            android:shadowRadius="4" />

        <TextView
            android:id="@+id/netflixHeader"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginStart="10dp"
            android:background="#66000000"
            android:paddingStart="8dp"
            android:paddingTop="4dp"
            android:paddingEnd="8dp"
            android:paddingBottom="4dp"
            android:text="NETFLIX TOP 10 • INDONESIA"
            android:textColor="#FFFFFFFF"
            android:textSize="10sp"
            android:fontFamily="@string/font_medium"
            android:letterSpacing="0.05" />
    </LinearLayout>

    <LinearLayout
        android:id="@+id/netflixContent"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_gravity="bottom"
        android:alpha="1"
        android:orientation="vertical"
        android:paddingStart="12dp"
        android:paddingTop="24dp"
        android:paddingEnd="12dp"
        android:paddingBottom="10dp">

        <TextView
            android:id="@+id/netflixTitle"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:maxLines="2"
            android:ellipsize="end"
            android:includeFontPadding="false"
            android:textColor="#FFFFFFFF"
            android:textSize="20sp"
            android:textStyle="bold"
            android:shadowColor="#CC000000"
            android:shadowDx="0"
            android:shadowDy="1"
            android:shadowRadius="3"
            android:fontFamily="@string/font_medium" />

        <TextView
            android:id="@+id/netflixBrief"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginTop="3dp"
            android:maxLines="1"
            android:ellipsize="end"
            android:textColor="#E6FFFFFF"
            android:textSize="11sp"
            android:fontFamily="@string/font_regular" />

        <LinearLayout
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginTop="8dp"
            android:gravity="center_vertical"
            android:orientation="horizontal">

            <TextView
                android:id="@+id/netflixMyList"
                android:layout_width="wrap_content"
                android:layout_height="32dp"
                android:background="@drawable/netflix_action_secondary"
                android:gravity="center"
                android:paddingStart="10dp"
                android:paddingEnd="10dp"
                android:text="＋ My List"
                android:textColor="#FFFFFFFF"
                android:textSize="11sp"
                android:fontFamily="@string/font_medium" />

            <TextView
                android:id="@+id/netflixWatch"
                android:layout_width="wrap_content"
                android:layout_height="32dp"
                android:layout_marginStart="7dp"
                android:background="@drawable/netflix_action_primary"
                android:gravity="center"
                android:paddingStart="12dp"
                android:paddingEnd="12dp"
                android:text="▶ Watch"
                android:textColor="#FFFFFFFF"
                android:textSize="11sp"
                android:fontFamily="@string/font_medium" />

            <TextView
                android:id="@+id/netflixPager"
                android:layout_width="0dp"
                android:layout_height="wrap_content"
                android:layout_weight="1"
                android:gravity="end|center_vertical"
                android:singleLine="true"
                android:text="1/10"
                android:textColor="#CCFFFFFF"
                android:textSize="9sp"
                android:fontFamily="@string/font_medium" />
        </LinearLayout>
    </LinearLayout>
</FrameLayout>
'''
(R / "layout/widget_netflix_top10.xml").write_text(netflix_xml)

(R / "drawable/netflix_artwork_scrim.xml").write_text(r'''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <gradient
        android:angle="270"
        android:startColor="#00000000"
        android:centerColor="#33000000"
        android:endColor="#EA000000"
        android:type="linear" />
</shape>
''')
(R / "drawable/netflix_action_primary.xml").write_text(r'''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#FFE50914" />
    <corners android:radius="18dp" />
</shape>
''')
(R / "drawable/netflix_action_secondary.xml").write_text(r'''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#66000000" />
    <stroke android:width="1dp" android:color="#CCFFFFFF" />
    <corners android:radius="18dp" />
</shape>
''')

# High-resolution Netflix image path: bypass the football badge /tiny rendition
# and 96px decode path, use a versioned cache key, and decode to the actual card
# dimensions. The existing small-badge behavior remains unchanged.
p = J / "Badges.java"
s = p.read_text()
edit(p,
     '    private static final LruCache<String, Bitmap> MEMORY = new LruCache<>(24);',
     '''    private static final int MEMORY_LIMIT_KB = Math.max(4096,
            (int) (Runtime.getRuntime().maxMemory() / 1024L / 10L));
    private static final LruCache<String, Bitmap> MEMORY =
            new LruCache<String, Bitmap>(MEMORY_LIMIT_KB) {
                @Override protected int sizeOf(String key, Bitmap value) {
                    return Math.max(1, value.getByteCount() / 1024);
                }
            };''',
     "bound bitmap memory by decoded size")

start = s.find("    static void show(ImageView view, String url, Executor io, Handler main, boolean placeholder) {")
end = s.find("    private static void none(ImageView view, boolean placeholder) {", start)
if start < 0 or end <= start:
    raise RuntimeError("Badge show method anchors missing")
show = r'''    private static boolean isNetflixArtworkUrl(String value) {
        if (value == null || !value.startsWith("https://")) return false;
        try {
            String host = new URL(value).getHost().toLowerCase(java.util.Locale.ROOT);
            return host.endsWith(".nflximg.net") || host.endsWith(".nflxso.net");
        } catch (Exception ignored) {
            return false;
        }
    }

    static void show(ImageView view, String url, Executor io, Handler main, boolean placeholder) {
        boolean netflix = isNetflixArtworkUrl(url);
        if (url == null || url.isEmpty() || !url.startsWith("https://")
                || !(url.startsWith("https://images.fotmob.com/") || url.contains("thesportsdb.com/")
                || url.startsWith("https://a.espncdn.com/") || netflix)) {
            none(view, placeholder);
            return;
        }
        final String cacheKey = netflix ? url + "#pbs-netflix-hq-v143" : url;
        if (cacheKey.equals(view.getTag()) && view.getDrawable() != null) return;
        view.setTag(cacheKey);
        Bitmap cached = MEMORY.get(cacheKey);
        if (cached != null) {
            view.setImageBitmap(cached);
            view.setVisibility(View.VISIBLE);
            return;
        }
        final int targetWidth = Math.max(view.getWidth(), netflix ? 480 : 96);
        final int targetHeight = Math.max(view.getHeight(), netflix ? 270 : 96);
        File dir = new File(view.getContext().getCacheDir(), "badges");
        io.execute(() -> {
            Bitmap bitmap = load(dir, url, targetWidth, targetHeight, netflix);
            main.post(() -> {
                if (!cacheKey.equals(view.getTag())) return;
                if (bitmap == null) {
                    none(view, placeholder);
                    return;
                }
                MEMORY.put(cacheKey, bitmap);
                view.setImageBitmap(bitmap);
                view.setVisibility(View.VISIBLE);
            });
        });
    }

'''
s = s[:start] + show + s[end:]
p.write_text(s)

s = p.read_text()
start = s.find("    private static Bitmap load(File dir, String url) {")
end = s.find("    private static byte[] download(String url) {", start)
if start < 0 or end <= start:
    raise RuntimeError("Badge image loader anchors missing")
loader = r'''    private static Bitmap load(File dir, String url, int targetWidth, int targetHeight, boolean netflix) {
        try {
            String cacheId = netflix ? url + "#pbs-netflix-hq-v143" : url;
            File file = new File(dir, sha1(cacheId) + ".png");
            if (!file.isFile()) {
                byte[] bytes;
                if (netflix) {
                    bytes = download(url);
                } else {
                    bytes = download(small(url));
                    if (bytes == null) bytes = download(url);
                }
                if (bytes == null) return null;
                //noinspection ResultOfMethodCallIgnored
                dir.mkdirs();
                try (FileOutputStream out = new FileOutputStream(file)) {
                    out.write(bytes);
                }
            }
            BitmapFactory.Options size = new BitmapFactory.Options();
            size.inJustDecodeBounds = true;
            BitmapFactory.decodeFile(file.getPath(), size);
            if (size.outWidth <= 0 || size.outHeight <= 0) return null;
            BitmapFactory.Options opts = new BitmapFactory.Options();
            if (netflix) {
                int sample = 1;
                while (sample < 16
                        && size.outWidth / (sample * 2) >= targetWidth
                        && size.outHeight / (sample * 2) >= targetHeight) {
                    sample *= 2;
                }
                opts.inSampleSize = sample;
            } else {
                opts.inSampleSize = Math.max(1, Math.min(size.outWidth, size.outHeight) / 96);
            }
            opts.inPreferredConfig = Bitmap.Config.ARGB_8888;
            Bitmap bitmap = BitmapFactory.decodeFile(file.getPath(), opts);
            if (bitmap == null) Files.deleteIfExists(file.toPath());
            return bitmap;
        } catch (Exception e) {
            return null;
        }
    }

'''
s = s[:start] + loader + s[end:]
p.write_text(s)

# CCTV: decode into a TextureView so the rounded parent outline clips the video.
# ZOOM fills the card while preserving aspect ratio (small edge crop, no stretching).
player_xml = r'''<?xml version="1.0" encoding="utf-8"?>
<androidx.media3.ui.PlayerView xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:id="@+id/pbsCctvPlayerSurface"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@android:color/transparent"
    app:surface_type="texture_view"
    app:resize_mode="zoom"
    app:use_controller="false" />
'''
(R / "layout/pbs_cctv_player.xml").write_text(player_xml)

def patch_cctv(path):
    s = path.read_text()
    old = 'surface=new PlayerView(a);surface.setUseController(false);surface.setFocusable(false);surface.setClickable(false);card.addView(surface,new FrameLayout.LayoutParams(-1,-1));'
    new = 'surface=(PlayerView)android.view.LayoutInflater.from(a).inflate(R.layout.pbs_cctv_player,card,false);surface.setUseController(false);surface.setResizeMode(androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_ZOOM);surface.setFocusable(false);surface.setClickable(false);card.addView(surface,new FrameLayout.LayoutParams(-1,-1));'
    if s.count(old) != 1:
        raise RuntimeError(f"{path}: CCTV PlayerView construction anchor mismatch")
    s = s.replace(old, new, 1)

    old = 'title=label(a,12);FrameLayout.LayoutParams top=new FrameLayout.LayoutParams(-1,-2,Gravity.TOP);card.addView(title,top);status=label(a,10);FrameLayout.LayoutParams bottom=new FrameLayout.LayoutParams(-1,-2,Gravity.BOTTOM);card.addView(status,bottom);'
    new = 'title=label(a,12);title.setMaxWidth(dp(a,240));FrameLayout.LayoutParams top=new FrameLayout.LayoutParams(-2,-2,Gravity.TOP|Gravity.START);top.setMargins(dp(a,8),dp(a,8),dp(a,8),0);card.addView(title,top);status=label(a,10);FrameLayout.LayoutParams bottom=new FrameLayout.LayoutParams(-2,-2,Gravity.BOTTOM|Gravity.START);bottom.setMargins(dp(a,8),0,dp(a,8),dp(a,8));card.addView(status,bottom);'
    if s.count(old) != 1:
        raise RuntimeError(f"{path}: CCTV overlay positioning anchor mismatch")
    s = s.replace(old, new, 1)

    old = 'static TextView label(Activity a,int size){TextView t=new TextView(a);t.setTextSize(size);t.setTextColor(Color.WHITE);t.setBackgroundColor(0xB0000000);t.setMaxLines(2);t.setEllipsize(android.text.TextUtils.TruncateAt.END);t.setPadding(8,4,8,4);return t;}'
    new = '''static int dp(Activity a,int value){return (int)(value*a.getResources().getDisplayMetrics().density+0.5f);}
        static TextView label(Activity a,int size){TextView t=new TextView(a);t.setTextSize(size);t.setTextColor(Color.WHITE);android.graphics.drawable.GradientDrawable bg=new android.graphics.drawable.GradientDrawable();bg.setColor(0xB0101820);bg.setCornerRadius(dp(a,7));t.setBackground(bg);t.setMaxLines(1);t.setEllipsize(android.text.TextUtils.TruncateAt.END);int pad=dp(a,8);t.setPadding(pad,dp(a,5),pad,dp(a,5));t.setElevation(dp(a,3));return t;}'''
    if s.count(old) != 1:
        raise RuntimeError(f"{path}: CCTV overlay style anchor mismatch")
    s = s.replace(old, new, 1)

    old = 'fullSurface=new PlayerView(activity);fullSurface.setUseController(false);'
    new = 'fullSurface=(PlayerView)android.view.LayoutInflater.from(activity).inflate(R.layout.pbs_cctv_player,null,false);fullSurface.setUseController(false);fullSurface.setResizeMode(androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_ZOOM);'
    if s.count(old) != 1:
        raise RuntimeError(f"{path}: CCTV fullscreen PlayerView anchor mismatch")
    path.write_text(s.replace(old, new, 1))

for path in (Path("../payload/PbsCctv.java"), J / "PbsCctv.java"):
    if not path.is_file():
        raise RuntimeError(f"Missing CCTV source: {path}")
    patch_cctv(path)

p = Path("launcher/app/build.gradle")
s = p.read_text()
if s.count("versionCode 52") != 1 or s.count("versionName '3.9.7'") != 1:
    raise RuntimeError("Launcher v1.0.43 version anchor mismatch")
p.write_text(s.replace("versionCode 52", "versionCode 53", 1)
              .replace("versionName '3.9.7'", "versionName '3.9.8'", 1))

home = (J / "HomeWidgets.java").read_text()
badges = (J / "Badges.java").read_text()
netflix = (R / "layout/widget_netflix_top10.xml").read_text()
cctv = (J / "PbsCctv.java").read_text()
checks = {
    "Netflix artwork fills the existing card": 'android:id="@+id/netflixPoster"' in netflix and 'android:layout_width="match_parent"' in netflix and 'android:layout_height="match_parent"' in netflix and 'android:scaleType="centerCrop"' in netflix,
    "Netflix artwork card clips to rounded outline": 'android:background="@drawable/widget_card_bg"' in netflix and 'android:clipToOutline="true"' in netflix,
    "Netflix rank and title are poster overlays": 'android:id="@+id/netflixRank"' in netflix and 'android:id="@+id/netflixTitle"' in netflix and 'android:id="@+id/netflixContent"' in netflix,
    "Netflix artwork uses a versioned high-resolution cache": "#pbs-netflix-hq-v143" in badges and "targetWidth" in badges and "targetHeight" in badges,
    "Netflix CDN bypasses tiny badge rendition": "if (netflix) {\n                    bytes = download(url);" in badges,
    "Netflix old positional artwork pairing is removed": "match = parsed.get(i)" not in home,
    "Netflix rank is formatted as two digits": 'String.format(Locale.US, "%02d", entry.rank)' in home,
    "CCTV uses TextureView": 'app:surface_type="texture_view"' in (R / "layout/pbs_cctv_player.xml").read_text(),
    "CCTV video fills card with ZOOM": "RESIZE_MODE_ZOOM" in cctv and 'app:resize_mode="zoom"' in (R / "layout/pbs_cctv_player.xml").read_text(),
    "CCTV labels are compact overlays": "Gravity.TOP|Gravity.START" in cctv and "Gravity.BOTTOM|Gravity.START" in cctv,
    "CCTV uses rounded shared card background": "card.setClipToOutline(true)" in cctv and "R.drawable.widget_card_bg" in cctv,
    "Launcher v3.9.8": "versionCode 53" in p.read_text() and "versionName '3.9.8'" in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.43 visual and media checks failed")
print("PBS CleanYourTV v1.0.43 Netflix Full Artwork & CCTV Full-Bleed Video patch applied.")
