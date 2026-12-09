from pathlib import Path

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
R = Path("launcher/app/src/main/res")

def edit(path, old, new, label):
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

p = J / "HomeWidgets.java"
s = p.read_text()

# Filter logo assets but retain the actual official Tudum poster URL.
old = r'''            String title = cleanNetflixText(alt).replaceFirst("(?i)^image:\\s*", "").trim();
            if (title.isEmpty()) continue;'''
new = r'''            String title = cleanNetflixText(alt).replaceFirst("(?i)^image:\\s*", "").trim();
            String imageKey = src.toLowerCase(Locale.ROOT);
            if (title.isEmpty() || imageKey.contains("logo")
                    || title.toLowerCase(Locale.ROOT).contains("tudum logo")) continue;'''
if s.count(old) != 1:
    raise RuntimeError("Netflix image alt/title filter anchor mismatch")
s = s.replace(old, new, 1)
p.write_text(s)
edit(p,
     'out.add(new NetflixEntry(out.size() + 1, title, "", titleId, ""));',
     'out.add(new NetflixEntry(out.size() + 1, title, src, titleId, ""));',
     "retain official Tudum poster URL")

old = '''            java.util.List<NetflixEntry> parsed = parseNetflixHtml(html);
            java.util.List<NetflixEntry> weekly = parseNetflixWeeklyJson(html);
            if (!weekly.isEmpty()) return weekly;
            return parsed;'''
new = r'''            java.util.List<NetflixEntry> parsed = parseNetflixHtml(html);
            java.util.List<NetflixEntry> weekly = parseNetflixWeeklyJson(html);
            if (!weekly.isEmpty()) {
                for (int i = 0; i < weekly.size(); i++) {
                    NetflixEntry item = weekly.get(i);
                    String key = item.title == null ? "" :
                            item.title.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "");
                    NetflixEntry match = null;
                    for (NetflixEntry image : parsed) {
                        String imageKey = image.title == null ? "" :
                                image.title.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "");
                        if (!key.isEmpty() && key.equals(imageKey)) {
                            match = image;
                            break;
                        }
                    }
                    // Both official Tudum lists are rank ordered. Use positional
                    // fallback only when their lengths match, avoiding article art.
                    if (match == null && parsed.size() == weekly.size() && i < parsed.size())
                        match = parsed.get(i);
                    if (match != null) {
                        if (isNetflixArtworkUrl(match.posterUrl)) item.posterUrl = match.posterUrl;
                        if ((item.titleId == null || item.titleId.isEmpty())
                                && match.titleId != null) item.titleId = match.titleId;
                    }
                }
                return weekly;
            }
            return parsed;'''
edit(p, old, new, "merge Tudum poster URLs into weeklyTopTen ranking")

edit(p, 'private static final String PREF_NETFLIX_CACHE = "pbs_netflix_top10_cache";',
     'private static final String PREF_NETFLIX_CACHE = "pbs_netflix_top10_cache_v142";',
     "Netflix cache version")
edit(p, 'private static final String PREF_NETFLIX_AT = "pbs_netflix_top10_at";',
     'private static final String PREF_NETFLIX_AT = "pbs_netflix_top10_at_v142";',
     "Netflix refresh timestamp version")
edit(p,
     '''                out.add(new NetflixEntry(o.optInt("rank", i + 1), title,
                        "", o.optString("id", ""), o.optString("brief", "")));''',
     '''                out.add(new NetflixEntry(o.optInt("rank", i + 1), title,
                        o.optString("poster", ""), o.optString("id", ""), o.optString("brief", "")));''',
     "restore cached poster URL")

edit(p, "private final TextView headerWeather, netflixRank;",
     "private final TextView headerWeather, netflixRank, netflixTitle;",
     "bind Netflix title view")
edit(p,
     "netflixRank = netflixCard.findViewById(R.id.netflixRank);",
     "netflixRank = netflixCard.findViewById(R.id.netflixRank);\n        netflixTitle = netflixCard.findViewById(R.id.netflixTitle);",
     "initialize Netflix title view")
edit(p,
     '''                    if (netflixEntries.isEmpty()) {
                        netflixRank.setText("—");
                        netflixPoster.setImageResource(R.drawable.badge_placeholder);
                    }''',
     '''                    if (netflixEntries.isEmpty()) {
                        netflixRank.setText("—");
                        netflixTitle.setText("Top 10 belum tersedia");
                        netflixPoster.setImageDrawable(null);
                        netflixPoster.setVisibility(View.GONE);
                    }''',
     "Netflix empty-feed state without placeholder")

start = s.find("    private void showNetflixEntry(int index) {")
end = s.find("    private static boolean isNetflixArtworkUrl", start)
if start < 0 or end < 0:
    raise RuntimeError("Netflix show/load method anchors missing")
replacement = r'''    private void showNetflixEntry(int index) {
        if (netflixEntries.isEmpty()) return;
        netflixIndex = Math.max(0, Math.min(index, netflixEntries.size() - 1));
        NetflixEntry entry = netflixEntries.get(netflixIndex);
        Runnable bind = () -> {
            netflixRank.setText("#" + entry.rank);
            netflixTitle.setText(entry.title == null ? "" : entry.title.trim());
            netflixTitle.setMaxLines(1);
            netflixTitle.setEllipsize(android.text.TextUtils.TruncateAt.END);
            netflixPoster.setScaleType(android.widget.ImageView.ScaleType.CENTER_CROP);

            // Hide the image until real artwork has been decoded.
            netflixPoster.setTag(null);
            netflixPoster.setImageDrawable(null);
            netflixPoster.setVisibility(View.GONE);
            if (isNetflixArtworkUrl(entry.posterUrl))
                Badges.show(netflixPoster, entry.posterUrl, io, main, false);
            fetchNetflixArtworkIfNeeded(entry);
        };
        netflixContent.animate().cancel();
        netflixContent.animate().alpha(0f).setDuration(170).withEndAction(() -> {
            bind.run();
            netflixContent.animate().alpha(1f).setDuration(220).start();
        }).start();
    }

'''
s = s[:start] + replacement + s[end:]
p.write_text(s)

edit(p,
     'String html = getNetflix("https://www.netflix.com/title/" + key, 2 * 1024 * 1024);',
     'String html = getNetflix("https://www.netflix.com/title/" + key, 6 * 1024 * 1024);',
     "Netflix title-page response budget")
edit(p,
     '''                String candidate = metaContent(html, "og:image").replace("&amp;", "&");
                if (!isNetflixArtworkUrl(candidate)) candidate = metaContent(html, "twitter:image").replace("&amp;", "&");''',
     '''                String candidate = metaContent(html, "og:image").replace("&amp;", "&");
                if (!isNetflixArtworkUrl(candidate))
                    candidate = metaContent(html, "og:image:secure_url").replace("&amp;", "&");
                if (!isNetflixArtworkUrl(candidate))
                    candidate = metaContent(html, "twitter:image").replace("&amp;", "&");
                if (!isNetflixArtworkUrl(candidate))
                    candidate = metaContent(html, "twitter:image:src").replace("&amp;", "&");''',
     "Netflix artwork metadata fallback chain")

p = J / "Badges.java"
edit(p,
     'c.setRequestProperty("Accept", "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8");',
     'c.setRequestProperty("Accept", "image/jpeg,image/png,image/webp,image/*;q=0.9,*/*;q=0.8");',
     "avoid AVIF on Android TV")
edit(p, "if (buf.size() > 4 * 1024 * 1024) return null;",
     "if (buf.size() > 8 * 1024 * 1024) return null;",
     "allow full-resolution Netflix artwork")

p = R / "layout/widget_netflix_top10.xml"
edit(p,
     '''    android:background="@drawable/widget_card_bg"
    android:clipToOutline="true">''',
     '''    android:background="@drawable/widget_card_bg"
    android:clipChildren="true"
    android:clipToPadding="true"
    android:clipToOutline="true">''',
     "clip Netflix card to rounded outline")
edit(p,
     '''        <TextView
            android:id="@+id/netflixRank"
            android:layout_width="wrap_content"
            android:layout_height="30dp"
            android:layout_gravity="bottom|start"
            android:layout_marginStart="8dp"
            android:layout_marginBottom="8dp"
            android:background="@drawable/netflix_rank_bg"
            android:gravity="center"
            android:minWidth="42dp"
            android:paddingStart="10dp"
            android:paddingEnd="10dp"
            android:text="#1"
            android:textColor="#FFFFFFFF"
            android:textSize="16sp"
            android:textStyle="bold"
            android:fontFamily="@string/font_medium" />''',
     '''        <LinearLayout
            android:id="@+id/netflixFooter"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_gravity="bottom"
            android:orientation="horizontal"
            android:gravity="center_vertical"
            android:paddingStart="8dp"
            android:paddingEnd="8dp"
            android:paddingBottom="8dp">
            <TextView
                android:id="@+id/netflixRank"
                android:layout_width="wrap_content"
                android:layout_height="30dp"
                android:background="@drawable/netflix_rank_bg"
                android:gravity="center"
                android:minWidth="42dp"
                android:paddingStart="10dp"
                android:paddingEnd="10dp"
                android:text="#1"
                android:textColor="#FFFFFFFF"
                android:textSize="16sp"
                android:textStyle="bold"
                android:fontFamily="@string/font_medium" />
            <TextView
                android:id="@+id/netflixTitle"
                android:layout_width="0dp"
                android:layout_height="wrap_content"
                android:layout_weight="1"
                android:layout_marginStart="8dp"
                android:maxLines="1"
                android:ellipsize="end"
                android:gravity="center_vertical"
                android:includeFontPadding="false"
                android:autoSizeTextType="uniform"
                android:autoSizeMinTextSize="11sp"
                android:autoSizeMaxTextSize="16sp"
                android:autoSizeStepGranularity="1sp"
                android:textColor="#FFFFFFFF"
                android:textSize="16sp"
                android:fontFamily="@string/font_medium" />
        </LinearLayout>''',
     "add title beside Netflix rank")
edit(p, 'android:scaleType="fitCenter"', 'android:scaleType="centerCrop"',
     "Netflix full-card poster crop")
edit(p, '            android:src="@drawable/badge_placeholder"\n', "",
     "remove round Netflix placeholder")
edit(p,
     '''                android:maxLines="1"
                android:ellipsize="end"
                android:textColor="#FFFFFFFF"
                android:textSize="20sp"''',
     '''                android:maxLines="1"
                android:ellipsize="end"
                android:gravity="center_vertical"
                android:includeFontPadding="false"
                android:autoSizeTextType="uniform"
                android:autoSizeMinTextSize="11sp"
                android:autoSizeMaxTextSize="16sp"
                android:autoSizeStepGranularity="1sp"
                android:textColor="#FFFFFFFF"
                android:textSize="16sp"''',
     "Netflix title auto-fit and font sizing")

old = 'card=new FrameLayout(a);card.setBackgroundColor(0xFF101820);card.setFocusable(true);'
new = ('card=new FrameLayout(a);card.setBackgroundResource(R.drawable.widget_card_bg);'
       'card.setClipToOutline(true);card.setClipChildren(true);card.setClipToPadding(true);'
       'card.setFocusable(true);')
for path in (Path("payload/PbsCctv.java"), J / "PbsCctv.java"):
    source = path.read_text()
    if old in source:
        if source.count(old) != 1:
            raise RuntimeError(f"{path}: CCTV card background anchor is not unique")
        path.write_text(source.replace(old, new, 1))
    elif new not in source:
        raise RuntimeError(f"{path}: CCTV rounded-card anchor missing")

p = Path("launcher/app/build.gradle")
s = p.read_text()
if s.count("versionCode 51") != 1 or s.count("versionName '3.9.6'") != 1:
    raise RuntimeError("Launcher v1.0.42 version anchor mismatch")
p.write_text(s.replace("versionCode 51", "versionCode 52", 1)
              .replace("versionName '3.9.6'", "versionName '3.9.7'", 1))

home = (J / "HomeWidgets.java").read_text()
badges = (J / "Badges.java").read_text()
netflix_xml = (R / "layout/widget_netflix_top10.xml").read_text()
cctv = (J / "PbsCctv.java").read_text()
checks = {
    "Tudum parser retains official poster URLs": 'new NetflixEntry(out.size() + 1, title, src, titleId, "")' in home,
    "weeklyTopTen records merge poster URLs": "item.posterUrl = match.posterUrl" in home,
    "v1.0.41 empty-poster cache is invalidated": "pbs_netflix_top10_cache_v142" in home and "pbs_netflix_top10_at_v142" in home,
    "Netflix rank and title are both bound": 'netflixRank.setText("#" + entry.rank)' in home and "netflixTitle.setText(entry.title" in home and "netflixTitle = netflixCard.findViewById(R.id.netflixTitle)" in home,
    "Netflix missing artwork hides the image": "netflixPoster.setVisibility(View.GONE)" in home,
    "Netflix title metadata has fallback keys": "og:image:secure_url" in home and "twitter:image:src" in home,
    "Netflix image request avoids AVIF": "image/avif" not in badges and "image/jpeg,image/png,image/webp" in badges,
    "Netflix artwork download limit is 8MB": "8 * 1024 * 1024" in badges,
    "Netflix card clips to shared rounded outline": 'android:background="@drawable/widget_card_bg"' in netflix_xml and 'android:clipToOutline="true"' in netflix_xml and 'android:clipChildren="true"' in netflix_xml,
    "Netflix title auto-fits and ellipsizes": 'android:autoSizeTextType="uniform"' in netflix_xml and 'android:ellipsize="end"' in netflix_xml,
    "Netflix round placeholder is removed": "badge_placeholder" not in netflix_xml,
    "CCTV card uses shared rounded PBS background": "R.drawable.widget_card_bg" in cctv and "card.setClipToOutline(true)" in cctv,
    "Launcher v3.9.7": "versionCode 52" in p.read_text() and "versionName '3.9.7'" in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.42 Netflix artwork/card-shape checks failed")
print("PBS CleanYourTV v1.0.42 Netflix artwork, title-fit and rounded-card patch applied.")
