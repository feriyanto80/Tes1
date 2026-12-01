from pathlib import Path
import re

APP = Path("app/src/main/kotlin/tv/cleanyour/app")

def edit(path, old, new, label, count=1):
    s = path.read_text()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {n}")
    path.write_text(s.replace(old, new, count))

# Verify the preferences read back from the TV after the normal request-id ACK.
# This prevents Manager from reporting a successful sync when the widget flags
# were not actually committed by Launcher.
p = APP / "AppRoot.kt"
edit(p,
'''        if (!acknowledged) throw IllegalStateException("Launcher belum mengonfirmasi penyimpanan pengaturan.")
    } finally { hold.close() }
}''',
'''        if (!acknowledged) throw IllegalStateException("Launcher belum mengonfirmasi penyimpanan pengaturan.")

        val stateUri = "content://com.gathin.tvhome.theme/pbs-wallpapers/pbs-manager-settings-state.txt"
        var stateVerified = false
        for (attempt in 0 until 10) {
            delay(250)
            val stateCheck = runCatching {
                session.exec(ShellLine("content read --uri " + stateUri),
                    ExecSpec(timeoutMs = 8000, idleTimeoutMs = 4000, stdoutCap = 2048, stderrCap = 1024,
                        retry = RetryClass.IDEMPOTENT_READ))
            }.getOrNull()
            if (stateCheck != null && stateCheck.exit == 0) {
                val stateLines = stateCheck.stdout.replace("\\r", "").trim().lines().map { it.trim() }
                if (stateLines.firstOrNull() == requestId) {
                    val actual = stateLines.drop(1).mapNotNull { line ->
                        val split = line.indexOf('=')
                        if (split <= 0) null else line.substring(0, split) to line.substring(split + 1)
                    }.toMap()
                    val expected = mapOf(
                        "show_prayer" to settings.showPrayer.toString(),
                        "show_calendar" to settings.showCalendar.toString(),
                        "show_football" to settings.showFootball.toString(),
                        "show_weather" to settings.showWeather.toString(),
                        "show_resource_center" to settings.showResourceCenter.toString(),
                    )
                    val mismatch = expected.entries
                        .filter { (key, value) -> actual[key] != value }
                        .joinToString(", ") { (key, value) -> key + " expected=" + value + " actual=" + (actual[key] ?: "missing") }
                    if (mismatch.isNotEmpty()) {
                        throw IllegalStateException("Pengaturan widget di TV tidak sama dengan Manager: " + mismatch)
                    }
                    stateVerified = true
                    break
                }
            }
        }
        if (!stateVerified) {
            throw IllegalStateException("Launcher belum mengembalikan status widget. Perbarui Launcher TV ke 3.7.8 melalui Manager, lalu ulangi Sinkronisasi.")
        }
    } finally { hold.close() }
}''',
"verify TV widget settings after sync")

# Make the completion message explicit: it is shown only after the TV read-back matches.
edit(p,
'''                                    "Pengaturan bola, sholat dan adzan berhasil disinkronkan ke TV."''',
'''                                    "Pengaturan berhasil disinkronkan dan diverifikasi di TV: widget sholat, kalender, bola, cuaca dan Resource Center."''',
"report verified widget sync")

# Bump the Manager release.
p = Path("app/build.gradle.kts")
s = p.read_text()
s, n1 = re.subn(r"versionCode\s*=\s*52\b", "versionCode = 53", s, count=1)
s, n2 = re.subn(r'versionName\s*=\s*"1\.0\.22"', 'versionName = "1.0.23"', s, count=1)
if n1 != 1 or n2 != 1:
    raise RuntimeError(f"Manager v1.0.23 version bump mismatch: code={n1}, name={n2}")
p.write_text(s)

checks = {
    "Manager verifies TV widget state file": "pbs-manager-settings-state.txt" in (APP / "AppRoot.kt").read_text(),
    "Manager compares all five widget booleans": all(x in (APP / "AppRoot.kt").read_text() for x in ("settings.showPrayer", "settings.showCalendar", "settings.showFootball", "settings.showWeather", "settings.showResourceCenter")),
    "Manager reports verified sync only after read-back": "Pengaturan berhasil disinkronkan dan diverifikasi di TV" in (APP / "AppRoot.kt").read_text(),
    "Manager 1.0.23": "versionCode = 53" in p.read_text() and 'versionName = "1.0.23"' in p.read_text(),
}
for name, ok in checks.items():
    print(("PASS: " if ok else "FAIL: ") + name)
if not all(checks.values()):
    raise SystemExit("PBS CleanYourTV v1.0.23 Manager patch checks failed")
