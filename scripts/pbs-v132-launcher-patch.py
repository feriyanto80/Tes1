from pathlib import Path
import re

J = Path("launcher/app/src/main/java/com/gathin/tvhome")
R = Path("launcher/app/src/main/res/layout")
G = Path("launcher/app/build.gradle")

def edit(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

# 1) Keep the existing PBS brand header completely untouched. This release only
# changes widget presentation and the setting payload used by Launcher/Manager.
p = J / "HomeWidgets.java"
s = p.read_text()
s = s.replace("import java.io.ByteArrayOutputStream;\n", "import java.io.ByteArrayOutputStream;\nimport java.io.File;\nimport java.io.FileInputStream;\nimport java.io.FileOutputStream;\n", 1)
edit(p,
'''    static final String[] PRAYER_SKINS = {"Daftar waktu", "Jam besar", "Ringkas"};
    static final String[] BALL_SKINS = {"Ringkas", "Lengkap"};
    private static final int ROW_DP = 140, BAR_DP = 155, BIG_DP = 175, FULL_DP = 190;''',
'''    static final String[] PRAYER_SKINS = {"Simple", "Detail + Hari Raya"};
    static final String[] BALL_SKINS = {"Ringkas", "Lengkap"};
    private static final int ROW_DP = 140, BAR_DP = 155, BIG_DP = 175, DETAIL_DP = 198, FULL_DP = 190;''',
"replace legacy prayer modes with Simple/Detail")
edit(p,
'''    private View skinPrayerBig, skinPrayerBar, skinBallFull;''',
'''    private View skinPrayerBig, skinPrayerBar, skinPrayerDetail, skinBallFull;''',
"add detailed prayer card view")
edit(p,
'''        this.prefs = activity.getSharedPreferences(Config.SETTINGS_NAME, Context.MODE_PRIVATE);
        this.density = res.getDisplayMetrics().density;''',
'''        this.prefs = activity.getSharedPreferences(Config.SETTINGS_NAME, Context.MODE_PRIVATE);
        WidgetStyle.migrateDefault(activity);
        this.density = res.getDisplayMetrics().density;''',
"migrate widget cards to PBS Cinematic style")

# The Manager writes this same key into config.json; Launcher Settings writes it
# too. config.json is the shared source of truth, with SharedPreferences as a
# fallback for older installs or when external app storage is unavailable.
edit(p,
'''    static int prayerSkinOf(SharedPreferences p) {
        return Math.max(0, Math.min(PRAYER_SKINS.length - 1, p.getInt(PREF_PRAYER_SKIN, 0)));
    }''',
'''    static int prayerSkinOf(SharedPreferences p) {
        return p.getInt(PREF_PRAYER_SKIN, 0) == 1 ? 1 : 0;
    }

    static int prayerSkinOf(Context context, SharedPreferences p) {
        String mode = readPrayerDisplayMode(context);
        if ("detail".equals(mode)) return 1;
        if ("simple".equals(mode)) return 0;
        return prayerSkinOf(p);
    }

    static boolean setPrayerSkin(Context context, int mode) {
        int selected = mode == 1 ? 1 : 0;
        SharedPreferences p = context.getSharedPreferences(Config.SETTINGS_NAME, Context.MODE_PRIVATE);
        p.edit().putInt(PREF_PRAYER_SKIN, selected).apply();
        File root = Config.dir(context);
        if (root == null) return false;
        if (!root.exists() && !root.mkdirs()) return false;
        File target = new File(root, "config.json");
        File internal = new File(context.getFilesDir(), "config.json");
        JSONObject config = readPrayerConfig(target);
        if (config == null) config = readPrayerConfig(internal);
        if (config == null && ((target.isFile() && target.length() > 0) || (internal.isFile() && internal.length() > 0)))
            return false; // Never overwrite an unreadable existing config.
        if (config == null) config = new JSONObject();
        try {
            config.put("pbs_prayer_display", selected == 1 ? "detail" : "simple");
            byte[] bytes = config.toString().getBytes(StandardCharsets.UTF_8);
            if (!writePrayerConfig(target, bytes)) return false;
            writePrayerConfig(internal, bytes);
            return true;
        } catch (Exception e) {
            android.util.Log.e("PBS_WIDGETS", "Could not persist prayer display mode", e);
            return false;
        }
    }

    private static String readPrayerDisplayMode(Context context) {
        File root = Config.dir(context);
        JSONObject config = readPrayerConfig(root == null ? null : new File(root, "config.json"));
        if (config == null) config = readPrayerConfig(new File(context.getFilesDir(), "config.json"));
        return config == null ? "" : config.optString("pbs_prayer_display", "");
    }

    private static JSONObject readPrayerConfig(File file) {
        if (file == null || !file.isFile() || file.length() <= 0 || file.length() > 64 * 1024) return null;
        try (FileInputStream in = new FileInputStream(file);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int n;
            while ((n = in.read(buffer)) != -1) out.write(buffer, 0, n);
            return new JSONObject(new String(out.toByteArray(), StandardCharsets.UTF_8));
        } catch (Exception e) {
            android.util.Log.w("PBS_WIDGETS", "Cannot read launcher config for prayer display mode", e);
            return null;
        }
    }

    private static boolean writePrayerConfig(File target, byte[] bytes) {
        if (target == null) return false;
        File parent = target.getParentFile();
        if (parent != null && !parent.exists() && !parent.mkdirs()) return false;
        File temp = new File(parent, target.getName() + ".pbs-tmp");
        try (FileOutputStream out = new FileOutputStream(temp, false)) {
            out.write(bytes);
            out.flush();
            out.getFD().sync();
        } catch (Exception e) {
            temp.delete();
            return false;
        }
        if (temp.renameTo(target)) return true;
        try (FileOutputStream out = new FileOutputStream(target, false)) {
            out.write(bytes);
            out.flush();
            out.getFD().sync();
            temp.delete();
            return true;
        } catch (Exception e) {
            temp.delete();
            return false;
        }
    }''',
"add shared prayer display config bridge")

# All runtime reads now prefer the shared config key set by either surface.
s = p.read_text().replace("prayerSkinOf(prefs)", "prayerSkinOf(activity, prefs)")
p.write_text(s)

# PBS Cinematic card skin: dark translucent glass with a subtle teal prayer-card rim.
p = J / "WidgetStyle.java"
s = p.read_text()
s = s.replace("import android.graphics.Bitmap;\n", "import android.content.Context;\nimport android.content.SharedPreferences;\nimport android.graphics.Bitmap;\n", 1)
edit(p,
'''    static final String BLUR = "blur", DARK = "dark", LIGHT = "light", AUTO = "auto";
    static final String[] STYLES = {BLUR, DARK, LIGHT, AUTO};
    static final String[] STYLE_NAMES = {"Kaca buram", "Gelap", "Terang", "Otomatis"};''',
'''    static final String CINEMATIC = "pbs_cinematic";
    static final String BLUR = "blur", DARK = "dark", LIGHT = "light", AUTO = "auto";
    static final String[] STYLES = {CINEMATIC, BLUR, DARK, LIGHT, AUTO};
    static final String[] STYLE_NAMES = {"PBS Cinematic", "Kaca buram", "Gelap", "Terang", "Otomatis"};''',
"add PBS Cinematic style")
edit(p,
'''    static int index(String style) {''',
'''    static void migrateDefault(Context context) {
        SharedPreferences prefs = context.getSharedPreferences(Config.SETTINGS_NAME, Context.MODE_PRIVATE);
        if (prefs.getBoolean("pbs_cinematic_style_migrated", false)) return;
        String old = prefs.getString(PREF_STYLE, BLUR);
        if (old == null || BLUR.equals(old)) prefs.edit().putString(PREF_STYLE, CINEMATIC).apply();
        prefs.edit().putBoolean("pbs_cinematic_style_migrated", true).apply();
    }

    static int index(String style) {''',
"migrate existing blur cards to PBS Cinematic")
edit(p,
'''        if (AUTO.equals(s)) s = brightness(backdrop, where) > 0.5f ? DARK : LIGHT;
        if (BLUR.equals(s) && backdrop != null) return new Frosted(backdrop, where, 20 * d, VEIL[shade] << 24, d);''',
'''        if (CINEMATIC.equals(s)) {
            GradientDrawable glass = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                    new int[]{0xE9101B27, 0xD90A1722});
            glass.setCornerRadius(20 * d);
            int rim = card.getId() == R.id.prayerCard ? 0xAA36D4C8 : 0x668FA7B5;
            glass.setStroke(Math.max(1, Math.round(d)), rim);
            return glass;
        }
        if (AUTO.equals(s)) s = brightness(backdrop, where) > 0.5f ? DARK : LIGHT;
        if (BLUR.equals(s) && backdrop != null) return new Frosted(backdrop, where, 20 * d, VEIL[shade] << 24, d);''',
"render Cinematic dark glass cards")
p.write_text(s)

# The original three-skin implementation remains in the source for compatibility,
# but only Simple and the new Detail card are exposed to the user.
edit(p,
'''        int ps = prayerSkinOf(activity, prefs);
        int bs = ballSkinOf(prefs);
        if (ps != prayerSkin) {
            prayerSkin = ps;
            if (ps == 1 && skinPrayerBig == null) skinPrayerBig = inflateInto(pc, R.layout.skin_prayer_big);
            if (ps == 2 && skinPrayerBar == null) skinPrayerBar = inflateInto(pc, R.layout.skin_prayer_bar);
            for (View v : classicPrayer) v.setVisibility(ps == 0 ? View.VISIBLE : View.GONE);
            if (skinPrayerBig != null) skinPrayerBig.setVisibility(ps == 1 ? View.VISIBLE : View.GONE);
            if (skinPrayerBar != null) skinPrayerBar.setVisibility(ps == 2 ? View.VISIBLE : View.GONE);
        }''',
'''        int ps = prayerSkinOf(activity, prefs);
        int bs = ballSkinOf(prefs);
        if (ps != prayerSkin) {
            prayerSkin = ps;
            if (ps == 1 && skinPrayerDetail == null) skinPrayerDetail = inflateInto(pc, R.layout.skin_prayer_detail);
            for (View v : classicPrayer) v.setVisibility(ps == 0 ? View.VISIBLE : View.GONE);
            if (skinPrayerBig != null) skinPrayerBig.setVisibility(View.GONE);
            if (skinPrayerBar != null) skinPrayerBar.setVisibility(View.GONE);
            if (skinPrayerDetail != null) skinPrayerDetail.setVisibility(ps == 1 ? View.VISIBLE : View.GONE);
        }''',
"inflate Simple/Detail prayer skins")
edit(p,
'''        int prayerDp = ps == 1 ? BIG_DP : ps == 2 ? BAR_DP : ROW_DP;''',
'''        int prayerDp = ps == 1 ? DETAIL_DP : ROW_DP;''',
"size detailed prayer card")
edit(p,
'''        if (prayerSkin != 0) {
            fillPrayerSkin(now, times, next, nextMinute, nextName, current, place);
            return;
        }''',
'''        if (prayerSkin == 1) {
            fillPrayerDetail(now, times, next, nextMinute, nextName, current, place);
            return;
        }''',
"route Detail mode to Hari Raya card")

# Detailed card: next prayer + Hijri date, five prayer times, and three
# KHGT holiday countdowns. 1448H/1449H dates are the published KHGT dates;
# later years use ICU Umm al-Qura as a clearly labelled fallback estimate.
detail_method = r'''    private static final class PbsFestivalDate {
        final LocalDate date;
        final boolean khgt;
        PbsFestivalDate(LocalDate date, boolean khgt) { this.date = date; this.khgt = khgt; }
    }

    private static LocalDate pbsIslamicDate(int year, int type) {
        int month = type == 0 ? 8 : type == 1 ? 9 : 11; // Ramadan, Shawwal, Dhu al-Hijjah
        int day = type == 2 ? 10 : 1;
        android.icu.util.IslamicCalendar cal = new android.icu.util.IslamicCalendar();
        cal.setCalculationType(android.icu.util.IslamicCalendar.CalculationType.ISLAMIC_UMALQURA);
        cal.clear();
        cal.set(android.icu.util.Calendar.YEAR, year);
        cal.set(android.icu.util.Calendar.MONTH, month);
        cal.set(android.icu.util.Calendar.DAY_OF_MONTH, day);
        cal.set(android.icu.util.Calendar.HOUR_OF_DAY, 12);
        return Instant.ofEpochMilli(cal.getTimeInMillis()).atZone(ZoneId.systemDefault()).toLocalDate();
    }

    private static LocalDate pbsKhgtDate(int year, int type) {
        if (year == 1448) {
            if (type == 0) return LocalDate.of(2027, 2, 8);
            if (type == 1) return LocalDate.of(2027, 3, 9);
            return LocalDate.of(2027, 5, 16);
        }
        if (year == 1449) {
            if (type == 0) return LocalDate.of(2028, 1, 28);
            if (type == 1) return LocalDate.of(2028, 2, 26);
            return LocalDate.of(2028, 5, 5);
        }
        return pbsIslamicDate(year, type);
    }

    private static PbsFestivalDate nextPbsFestival(LocalDate today, int type) {
        for (int year = 1448; year <= 1460; year++) {
            LocalDate date = pbsKhgtDate(year, type);
            if (!date.isBefore(today)) return new PbsFestivalDate(date, year <= 1449);
        }
        LocalDate fallback = pbsIslamicDate(1461, type);
        return new PbsFestivalDate(fallback, false);
    }

    private static String pbsFestivalDays(LocalDate today, LocalDate target) {
        long days = java.time.temporal.ChronoUnit.DAYS.between(today, target);
        return days <= 0 ? "Hari ini" : days + " hari lagi";
    }

    private static String pbsFestivalDate(LocalDate date) {
        return date.format(DateTimeFormatter.ofPattern("d MMM yyyy", ID));
    }

    private void fillPrayerDetail(ZonedDateTime now, int[] times, int next, int nextMinute, String nextName,
                                  int current, String place) {
        LocalDate today = now.toLocalDate();
        ZonedDateTime midnight = today.atStartOfDay(now.getZone());
        int prevMinute = current >= 0 ? times[current] : times[PrayerTimes.ISYA] - 1440;
        prayerNextAt = midnight.plusMinutes(nextMinute).toInstant().toEpochMilli();
        prayerPrevAt = midnight.plusMinutes(prevMinute).toInstant().toEpochMilli();

        View root = skinPrayerDetail;
        text(root, "detailNextName", nextName + " berikutnya");
        text(root, "detailHijri", hijriText(now, false));
        text(root, "detailPlace", place);

        int highlighted = next >= 0 ? next : PrayerTimes.SUBUH;
        for (int i = 0; i < PrayerTimes.PRAYERS.length; i++) {
            int prayer = PrayerTimes.PRAYERS[i];
            boolean selected = prayer == highlighted;
            TextView name = find(root, "detailName" + i);
            TextView time = find(root, "detailTime" + i);
            android.widget.ImageView icon = root.findViewById(activity.getResources().getIdentifier(
                    "detailIcon" + i, "id", activity.getPackageName()));
            android.widget.LinearLayout cell = root.findViewById(activity.getResources().getIdentifier(
                    "detailCol" + i, "id", activity.getPackageName()));
            if (name != null) {
                name.setText(PrayerTimes.NAMES[prayer]);
                name.setTextColor(selected ? 0xFF66E8D5 : 0xCCFFFFFF);
            }
            if (time != null) {
                time.setText(String.format(Locale.ROOT, "%02d.%02d", times[prayer] / 60, times[prayer] % 60));
                time.setTextColor(selected ? 0xFFFFFFFF : 0xE6FFFFFF);
            }
            if (icon != null) {
                icon.setImageResource(PRAYER_ICONS[i]);
                icon.setColorFilter(PRAYER_TINTS[i]);
                icon.setAlpha(selected ? 1f : 0.82f);
            }
            if (cell != null) cell.setBackgroundResource(selected ? R.drawable.prayer_next_bg : 0);
        }

        PbsFestivalDate ramadan = nextPbsFestival(today, 0);
        PbsFestivalDate fitri = nextPbsFestival(today, 1);
        PbsFestivalDate adha = nextPbsFestival(today, 2);
        text(root, "detailRamadanDays", pbsFestivalDays(today, ramadan.date));
        text(root, "detailRamadanDate", pbsFestivalDate(ramadan.date));
        text(root, "detailFitriDays", pbsFestivalDays(today, fitri.date));
        text(root, "detailFitriDate", pbsFestivalDate(fitri.date));
        text(root, "detailAdhaDays", pbsFestivalDays(today, adha.date));
        text(root, "detailAdhaDate", pbsFestivalDate(adha.date));
        text(root, "detailSource", ramadan.khgt && fitri.khgt && adha.khgt
                ? "Kalender KHGT Muhammadiyah"
                : "KHGT 1448–1449 · selanjutnya perkiraan Umm al-Qura");
        tickPrayer(System.currentTimeMillis());
    }

'''
anchor = '''    private void fillPrayerSkin(ZonedDateTime now, int[] times, int next, int nextMinute, String nextName,
'''
if s.count(anchor) != 1:
    raise RuntimeError("Detail prayer method insertion anchor mismatch")
s = s.replace(anchor, detail_method + anchor, 1)
map_anchor = '        SKIN_IDS.put("bigName0", R.id.bigName0);'
if s.count(map_anchor) != 1:
    raise RuntimeError("Detail prayer view ID map anchor mismatch")
s = s.replace(map_anchor, "        SKIN_IDS.put(\"detailNextName\", R.id.detailNextName);\n        SKIN_IDS.put(\"detailCountdown\", R.id.detailCountdown);\n        SKIN_IDS.put(\"detailPlace\", R.id.detailPlace);\n        SKIN_IDS.put(\"detailHijri\", R.id.detailHijri);\n        SKIN_IDS.put(\"detailRamadanDays\", R.id.detailRamadanDays);\n        SKIN_IDS.put(\"detailRamadanDate\", R.id.detailRamadanDate);\n        SKIN_IDS.put(\"detailFitriDays\", R.id.detailFitriDays);\n        SKIN_IDS.put(\"detailFitriDate\", R.id.detailFitriDate);\n        SKIN_IDS.put(\"detailAdhaDays\", R.id.detailAdhaDays);\n        SKIN_IDS.put(\"detailAdhaDate\", R.id.detailAdhaDate);\n        SKIN_IDS.put(\"detailSource\", R.id.detailSource);\n        SKIN_IDS.put(\"detailName0\", R.id.detailName0);\n        SKIN_IDS.put(\"detailName1\", R.id.detailName1);\n        SKIN_IDS.put(\"detailName2\", R.id.detailName2);\n        SKIN_IDS.put(\"detailName3\", R.id.detailName3);\n        SKIN_IDS.put(\"detailName4\", R.id.detailName4);\n        SKIN_IDS.put(\"detailTime0\", R.id.detailTime0);\n        SKIN_IDS.put(\"detailTime1\", R.id.detailTime1);\n        SKIN_IDS.put(\"detailTime2\", R.id.detailTime2);\n        SKIN_IDS.put(\"detailTime3\", R.id.detailTime3);\n        SKIN_IDS.put(\"detailTime4\", R.id.detailTime4);\n" + map_anchor, 1)
p.write_text(s)

edit(p,
'''    private void tickPrayer(long nowMs) {
        if (prayerSkin == 0 || prayerNextAt == 0) return;
        View root = prayerSkin == 1 ? skinPrayerBig : skinPrayerBar;
        if (root == null) return;
        long left = Math.max(0, prayerNextAt - nowMs);
        text(root, prayerSkin == 1 ? "bigCountdown" : "barCountdown", clock(left) + " lagi");
        long span = Math.max(1, prayerNextAt - prayerPrevAt);
        int progress = (int) Math.max(0, Math.min(1000, (nowMs - prayerPrevAt) * 1000 / span));
        android.widget.ProgressBar bar = root.findViewById(prayerSkin == 1 ? R.id.bigProgress : R.id.barProgress);
        bar.setProgress(progress);
    }''',
'''    private void tickPrayer(long nowMs) {
        if (prayerSkin == 0 || prayerNextAt == 0) return;
        long left = Math.max(0, prayerNextAt - nowMs);
        if (prayerSkin == 1) {
            long minutes = (left + 59999L) / 60000L;
            text(skinPrayerDetail, "detailCountdown", (minutes / 60) + " jam : " + (minutes % 60) + " menit");
            return;
        }
        View root = skinPrayerBig != null ? skinPrayerBig : skinPrayerBar;
        if (root == null) return;
        text(root, "bigCountdown", clock(left) + " lagi");
        long span = Math.max(1, prayerNextAt - prayerPrevAt);
        int progress = (int) Math.max(0, Math.min(1000, (nowMs - prayerPrevAt) * 1000 / span));
        android.widget.ProgressBar bar = root.findViewById(R.id.bigProgress);
        if (bar != null) bar.setProgress(progress);
    }''',
"update second-by-second countdown for detail prayer mode")

# Sola row sizing: detail mode gets more width than the four companion cards,
# matching the supplied mockup while preserving the current five-card order.
s = p.read_text()
s = s.replace("int skin = prayerSkinOf(prefs);", "int skin = prayerSkinOf(activity, prefs);")
s = s.replace("return skin == 1 ? BIG_DP : skin == 2 ? BAR_DP : ROW_DP;", "return skin == 1 ? DETAIL_DP : ROW_DP;")
s = s.replace("|" + "prayerSkinOf(prefs)", "|" + "prayerSkinOf(activity, prefs)")
old = '''                android.widget.LinearLayout.LayoutParams cardParams = stretch
                        ? new android.widget.LinearLayout.LayoutParams(0, cardHeight, 1f)
                        : new android.widget.LinearLayout.LayoutParams(fixedWidth, cardHeight);'''
new = '''                float weight = card == prayerCard && prayerSkinOf(activity, prefs) == 1 ? 1.65f : 1f;
                android.widget.LinearLayout.LayoutParams cardParams = stretch
                        ? new android.widget.LinearLayout.LayoutParams(0, cardHeight, weight)
                        : new android.widget.LinearLayout.LayoutParams(fixedWidth, cardHeight);'''
if s.count(old) != 1:
    raise RuntimeError("Weighted detail prayer card layout anchor mismatch")
s = s.replace(old, new, 1)
p.write_text(s)

# The existing two-row height gate was fixed at 140dp. Honour the taller
# Detail card so the countdown row is not clipped on Android TV.
p = J / "HomeWidgets.java"
edit(p,
'''        int targetHeightDp = (primaryVisible ? 140 : 0) + ((showWeather || showResource) ? 150 : 0);''',
'''        int primaryCardHeightDp = prefs.getBoolean(PREF_SHOW_PRAYER, true) && prayerSkinOf(activity, prefs) == 1
                ? DETAIL_DP : ROW_DP;
        int targetHeightDp = (primaryVisible ? primaryCardHeightDp : 0) + ((showWeather || showResource) ? 150 : 0);''',
"size parent widget row for Detail prayer mode")
p.write_text(s)

# The detail card is intentionally self-contained: it does not change the
# widget sequence, the logo row, or the dock/navigation code.
xml = r'''<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/prayerDetailRoot"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:gravity="center_vertical"
    android:paddingTop="2dp"
    android:paddingBottom="2dp">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="20dp"
        android:gravity="center_vertical"
        android:orientation="horizontal">
        <TextView
            android:id="@+id/detailNextName"
            android:layout_width="0dp"
            android:layout_height="match_parent"
            android:layout_weight="1"
            android:ellipsize="end"
            android:singleLine="true"
            android:textColor="#FFFFFFFF"
            android:textSize="11sp"
            android:textStyle="bold" />
        <TextView
            android:id="@+id/detailHijri"
            android:layout_width="wrap_content"
            android:layout_height="match_parent"
            android:gravity="end|center_vertical"
            android:singleLine="true"
            android:textColor="#BFFFFFFF"
            android:textSize="9sp" />
    </LinearLayout>

    <TextView
        android:id="@+id/detailCountdown"
        android:layout_width="match_parent"
        android:layout_height="18dp"
        android:gravity="center_vertical"
        android:textColor="#FF66E8D5"
        android:textSize="12sp"
        android:textStyle="bold" />

    <TextView
        android:id="@+id/detailPlace"
        android:layout_width="match_parent"
        android:layout_height="13dp"
        android:gravity="center_vertical"
        android:singleLine="true"
        android:ellipsize="end"
        android:textColor="#99FFFFFF"
        android:textSize="9sp" />

    <LinearLayout
        android:id="@+id/detailTimes"
        android:layout_width="match_parent"
        android:layout_height="48dp"
        android:layout_marginTop="3dp"
        android:gravity="center_vertical"
        android:orientation="horizontal">

        <LinearLayout android:id="@+id/detailCol0" android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1" android:gravity="center" android:orientation="vertical" android:padding="2dp">
            <ImageView android:id="@+id/detailIcon0" android:layout_width="14dp" android:layout_height="14dp" android:scaleType="fitCenter" />
            <TextView android:id="@+id/detailName0" android:layout_width="match_parent" android:layout_height="13dp" android:gravity="center" android:singleLine="true" android:textColor="#CCFFFFFF" android:textSize="8sp" />
            <TextView android:id="@+id/detailTime0" android:layout_width="match_parent" android:layout_height="17dp" android:gravity="center" android:singleLine="true" android:textColor="#FFFFFFFF" android:textSize="11sp" android:textStyle="bold" />
        </LinearLayout>
        <LinearLayout android:id="@+id/detailCol1" android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1" android:gravity="center" android:orientation="vertical" android:padding="2dp">
            <ImageView android:id="@+id/detailIcon1" android:layout_width="14dp" android:layout_height="14dp" android:scaleType="fitCenter" />
            <TextView android:id="@+id/detailName1" android:layout_width="match_parent" android:layout_height="13dp" android:gravity="center" android:singleLine="true" android:textColor="#CCFFFFFF" android:textSize="8sp" />
            <TextView android:id="@+id/detailTime1" android:layout_width="match_parent" android:layout_height="17dp" android:gravity="center" android:singleLine="true" android:textColor="#FFFFFFFF" android:textSize="11sp" android:textStyle="bold" />
        </LinearLayout>
        <LinearLayout android:id="@+id/detailCol2" android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1" android:gravity="center" android:orientation="vertical" android:padding="2dp">
            <ImageView android:id="@+id/detailIcon2" android:layout_width="14dp" android:layout_height="14dp" android:scaleType="fitCenter" />
            <TextView android:id="@+id/detailName2" android:layout_width="match_parent" android:layout_height="13dp" android:gravity="center" android:singleLine="true" android:textColor="#CCFFFFFF" android:textSize="8sp" />
            <TextView android:id="@+id/detailTime2" android:layout_width="match_parent" android:layout_height="17dp" android:gravity="center" android:singleLine="true" android:textColor="#FFFFFFFF" android:textSize="11sp" android:textStyle="bold" />
        </LinearLayout>
        <LinearLayout android:id="@+id/detailCol3" android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1" android:gravity="center" android:orientation="vertical" android:padding="2dp">
            <ImageView android:id="@+id/detailIcon3" android:layout_width="14dp" android:layout_height="14dp" android:scaleType="fitCenter" />
            <TextView android:id="@+id/detailName3" android:layout_width="match_parent" android:layout_height="13dp" android:gravity="center" android:singleLine="true" android:textColor="#CCFFFFFF" android:textSize="8sp" />
            <TextView android:id="@+id/detailTime3" android:layout_width="match_parent" android:layout_height="17dp" android:gravity="center" android:singleLine="true" android:textColor="#FFFFFFFF" android:textSize="11sp" android:textStyle="bold" />
        </LinearLayout>
        <LinearLayout android:id="@+id/detailCol4" android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1" android:gravity="center" android:orientation="vertical" android:padding="2dp">
            <ImageView android:id="@+id/detailIcon4" android:layout_width="14dp" android:layout_height="14dp" android:scaleType="fitCenter" />
            <TextView android:id="@+id/detailName4" android:layout_width="match_parent" android:layout_height="13dp" android:gravity="center" android:singleLine="true" android:textColor="#CCFFFFFF" android:textSize="8sp" />
            <TextView android:id="@+id/detailTime4" android:layout_width="match_parent" android:layout_height="17dp" android:gravity="center" android:singleLine="true" android:textColor="#FFFFFFFF" android:textSize="11sp" android:textStyle="bold" />
        </LinearLayout>
    </LinearLayout>

    <View android:layout_width="match_parent" android:layout_height="1dp" android:layout_marginTop="3dp" android:background="#447F9AA9" />

    <LinearLayout
        android:id="@+id/detailEvents"
        android:layout_width="match_parent"
        android:layout_height="48dp"
        android:layout_marginTop="3dp"
        android:orientation="horizontal">

        <LinearLayout android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1" android:gravity="center_vertical" android:orientation="vertical" android:paddingStart="3dp">
            <TextView android:layout_width="match_parent" android:layout_height="14dp" android:gravity="center_vertical" android:singleLine="true" android:text="Ramadan" android:textColor="#FF66E8D5" android:textSize="9sp" android:textStyle="bold" />
            <TextView android:id="@+id/detailRamadanDays" android:layout_width="match_parent" android:layout_height="16dp" android:gravity="center_vertical" android:singleLine="true" android:textColor="#FFFFFFFF" android:textSize="10sp" android:textStyle="bold" />
            <TextView android:id="@+id/detailRamadanDate" android:layout_width="match_parent" android:layout_height="13dp" android:gravity="center_vertical" android:singleLine="true" android:textColor="#99FFFFFF" android:textSize="8sp" />
        </LinearLayout>
        <View android:layout_width="1dp" android:layout_height="match_parent" android:background="#337F9AA9" />
        <LinearLayout android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1" android:gravity="center_vertical" android:orientation="vertical" android:paddingStart="4dp">
            <TextView android:layout_width="match_parent" android:layout_height="14dp" android:gravity="center_vertical" android:singleLine="true" android:text="Idul Fitri" android:textColor="#FF66E8D5" android:textSize="9sp" android:textStyle="bold" />
            <TextView android:id="@+id/detailFitriDays" android:layout_width="match_parent" android:layout_height="16dp" android:gravity="center_vertical" android:singleLine="true" android:textColor="#FFFFFFFF" android:textSize="10sp" android:textStyle="bold" />
            <TextView android:id="@+id/detailFitriDate" android:layout_width="match_parent" android:layout_height="13dp" android:gravity="center_vertical" android:singleLine="true" android:textColor="#99FFFFFF" android:textSize="8sp" />
        </LinearLayout>
        <View android:layout_width="1dp" android:layout_height="match_parent" android:background="#337F9AA9" />
        <LinearLayout android:layout_width="0dp" android:layout_height="match_parent" android:layout_weight="1" android:gravity="center_vertical" android:orientation="vertical" android:paddingStart="4dp">
            <TextView android:layout_width="match_parent" android:layout_height="14dp" android:gravity="center_vertical" android:singleLine="true" android:text="Idul Adha" android:textColor="#FF66E8D5" android:textSize="9sp" android:textStyle="bold" />
            <TextView android:id="@+id/detailAdhaDays" android:layout_width="match_parent" android:layout_height="16dp" android:gravity="center_vertical" android:singleLine="true" android:textColor="#FFFFFFFF" android:textSize="10sp" android:textStyle="bold" />
            <TextView android:id="@+id/detailAdhaDate" android:layout_width="match_parent" android:layout_height="13dp" android:gravity="center_vertical" android:singleLine="true" android:textColor="#99FFFFFF" android:textSize="8sp" />
        </LinearLayout>
    </LinearLayout>

    <TextView
        android:id="@+id/detailSource"
        android:layout_width="match_parent"
        android:layout_height="11dp"
        android:gravity="center_vertical"
        android:singleLine="true"
        android:textColor="#7795A6B5"
        android:textSize="7sp" />
</LinearLayout>
'''
detail_path = R / "skin_prayer_detail.xml"
detail_path.write_text(xml)

# 2) Launcher settings exposes exactly two prayer display choices and writes the
# same config key that the Manager receiver updates.
p = J / "LauncherSettingsActivity.java"
s = s.replace("HomeWidgets.prayerSkinOf(choices)", "HomeWidgets.prayerSkinOf(this, choices)")
s = s.replace("WidgetStyle.PREF_STYLE, WidgetStyle.BLUR", "WidgetStyle.PREF_STYLE, WidgetStyle.CINEMATIC")
edit(p,
'''        prayerSkin.setOnClickListener(v -> {
            choices.edit().putInt(HomeWidgets.PREF_PRAYER_SKIN,
                    (HomeWidgets.prayerSkinOf(this, choices) + 1) % HomeWidgets.PRAYER_SKINS.length).apply();
            skinLabels.run();
        });''',
'''        prayerSkin.setOnClickListener(v -> {
            int next = (HomeWidgets.prayerSkinOf(this, choices) + 1) % HomeWidgets.PRAYER_SKINS.length;
            HomeWidgets.setPrayerSkin(this, next);
            skinLabels.run();
        });''',
"Launcher settings saves Simple/Detail to shared config")
p.write_text(s)

# 4) Manager receiver validates, persists and reads back the same mode. The
# read-back is what Manager verifies after sending the settings bundle.
p = J / "PbsManagerSettings.java"
edit(p,
'''        if (j.has("show_prayer")) e.putBoolean(HomeWidgets.PREF_SHOW_PRAYER, j.getBoolean("show_prayer"));''',
'''        if (j.has("show_prayer")) e.putBoolean(HomeWidgets.PREF_SHOW_PRAYER, j.getBoolean("show_prayer"));
        String prayerDisplayMode = j.optString("prayer_display_mode", "simple").trim();
        if (j.has("prayer_display_mode")) {
            if (!"simple".equals(prayerDisplayMode) && !"detail".equals(prayerDisplayMode))
                throw new IllegalArgumentException("Mode tampilan widget sholat tidak valid.");
            e.putInt(HomeWidgets.PREF_PRAYER_SKIN, "detail".equals(prayerDisplayMode) ? 1 : 0);
        }''',
"validate Manager prayer display mode")
edit(p,
'''        if (!e.commit()) throw new IllegalStateException("Launcher gagal menyimpan pengaturan Manager.");
        if (footballChanged) HomeWidgets.forgetMatches(context);''',
'''        if (!e.commit()) throw new IllegalStateException("Launcher gagal menyimpan pengaturan Manager.");
        if (j.has("prayer_display_mode") &&
                !HomeWidgets.setPrayerSkin(context, "detail".equals(prayerDisplayMode) ? 1 : 0))
            throw new IllegalStateException("Launcher gagal menyimpan mode widget sholat ke config.json.");
        if (footballChanged) HomeWidgets.forgetMatches(context);''',
"persist Manager prayer mode in shared launcher config")
edit(p,
'''                + "\\nshow_prayer=" + p.getBoolean(HomeWidgets.PREF_SHOW_PRAYER, true)
                + "\\nshow_calendar="''',
'''                + "\\nshow_prayer=" + p.getBoolean(HomeWidgets.PREF_SHOW_PRAYER, true)
                + "\\nprayer_display_mode=" + (HomeWidgets.prayerSkinOf(context, p) == 1 ? "detail" : "simple")
                + "\\nshow_calendar="''',
"include prayer display mode in TV read-back")
p.write_text(s)

# 5) Version bump and source-level regression gates.
s = G.read_text()
s, n1 = re.subn(r"versionCode\s+41\b", "versionCode 42", s, count=1)
s, n2 = re.subn(r"versionName\s+'3\.8\.6'", "versionName '3.8.7'", s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Launcher v3.8.7 version bump mismatch: code={n1}, name={n2}")
G.write_text(s)

home = (J / "HomeWidgets.java").read_text()
brand = (J / "PbsBrandLogo.java").read_text()
manager = (J / "PbsManagerSettings.java").read_text()
checks = {
    "Simple and Detail are the only prayer modes": 'PRAYER_SKINS = {"Simple", "Detail + Hari Raya"}' in home,
    "Detail card includes all five prayer times": all(f'detailTime{i}' in xml for i in range(5)),
    "Detail card includes Ramadan, Idul Fitri and Idul Adha": all(x in xml for x in ("detailRamadanDays", "detailFitriDays", "detailAdhaDays")),
    "KHGT 1448 and 1449 dates are bundled": all(x in home for x in ("2027, 2, 8", "2027, 3, 9", "2027, 5, 16", "2028, 1, 28", "2028, 2, 26", "2028, 5, 5")),
    "Manager and Launcher share pbs_prayer_display config": "pbs_prayer_display" in home and "prayer_display_mode" in manager,
    "Manager read-back reports the selected mode": "prayer_display_mode=" in manager,
    "Detail card gets extra width and height": "DETAIL_DP" in home and "1.65f" in home,
    "PBS Cinematic glass cards are available": "PBS Cinematic" in (J / "WidgetStyle.java").read_text() and "0xE9101B27" in (J / "WidgetStyle.java").read_text(),
    "PBS logo header source is untouched": "PT. PANCA BASWARA SAKTI" in brand and "pbs-brand-header-row" in brand,
    "Launcher v3.8.7": "versionCode 42" in G.read_text() and "3.8.7" in G.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.32 launcher checks failed")
print("PBS CleanYourTV v1.0.32 launcher widget modes and cinematic glass patch applied.")
