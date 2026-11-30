from pathlib import Path
import re

# v1.0.15: keep the upstream WIZARD_WIFI protection. Offer the existing
# consent-gated, rollback-capable helper only for the reported Sharp model.
root = Path(".")
p = root / "core/flows/src/main/kotlin/tv/cleanyour/core/flows/SetupMachine.kt"
s = p.read_text()
old = "        if (!deps.homeHelper) return null\n"
new = """        if (!deps.homeHelper) return null
        // PBS v1.0.15: conservative initial rollout, never force the wizard off.
        val f = snap.facts
        if (!f.brand.equals("SHARP", ignoreCase = true) ||
            !f.model.equals("AQUOS-TVW24A", ignoreCase = true) ||
            !f.device.equals("gilmore", ignoreCase = true) ||
            f.sdk != 34) return null
        if (block != HomeBlock.WIZARD_WIFI &&
            block != HomeBlock.WIZARD_WIFI_UNKNOWN &&
            block != HomeBlock.WIZARD_STAYS_ON) return null
"""
assert s.count(old) == 1, "Helper offer anchor changed"
s = s.replace(old, new, 1)
assert "HomeHelper.refusal(snap, stocks, refusesOtherHomes = false, build = true)" in s
assert "val helper = helperStock != null && draft.homeHelper" in s
assert "installLauncher = possible || helper, takeover = possible, homeHelper = helper" in s
p.write_text(s)
# Leave all existing user consent, accessibility conflict checks, engine
# watchdog, stock launcher and wizard protections untouched.
gradle = root / "app/build.gradle.kts"
s = gradle.read_text()
s, n1 = re.subn(r"versionCode\s*=\s*43\b", "versionCode = 45", s, count=1)
s, n2 = re.subn(r'versionName\s*=\s*"1\.0\.13"', 'versionName = "1.0.15"', s, count=1)
assert n1 == n2 == 1, (n1, n2)
gradle.write_text(s)
print("PASS: SHARP AQUOS-TVW24A / gilmore / API 34 guarded helper offer")
print("PASS: upstream opt-in consent and helper planner gates preserved")
print("PASS: Manager 1.0.15 / versionCode 45")
