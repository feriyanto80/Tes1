from pathlib import Path

ROOT = Path(".")
FEATURE = ROOT / "feature/launcher/src/main/kotlin/tv/cleanyour/feature/launcher"
p = FEATURE / "WallpaperStudio.kt"
s = p.read_text()

def once(old, new, label):
    global s
    count = s.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    s = s.replace(old, new, 1)

# The parent gallery must not be dismissible while a transfer is in progress.
once(
'''    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false),
''',
'''    Dialog(
        onDismissRequest = { if (!applying) onDismiss() },
        properties = DialogProperties(usePlatformDefaultWidth = false),
''',
"guard gallery dismissal during transfer")

once(
'''                    TextButton(onClick = onDismiss) { Text("Kembali") }
''',
'''                    TextButton(enabled = !applying, onClick = onDismiss) { Text("Tutup") }
''',
"disable close action while transfer runs")

# Keep a dedicated title for the foreground progress window.
once(
'''    var applying by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("") }
''',
'''    var applying by remember { mutableStateOf(false) }
    var applyingTitle by remember { mutableStateOf("") }
    var status by remember { mutableStateOf("") }
''',
"add foreground transfer title")

# The progress belongs in its own Dialog, not in the gallery behind the preview AlertDialog.
once(
'''                if (busy || applying) LinearProgressIndicator(Modifier.fillMaxWidth().padding(top = 6.dp))
''',
'''                if (busy) LinearProgressIndicator(Modifier.fillMaxWidth().padding(top = 6.dp))
''',
"remove hidden background transfer indicator")

# Close the preview immediately after the user confirms. The separate progress Dialog then becomes
# the topmost window for the whole download, ADB transfer and Launcher acknowledgement sequence.
once(
'''                        scope.launch {
                            applying = true
                            status = "Mengunduh file wallpaper..."
                            try {
                                val bytes = withContext(Dispatchers.IO) { downloadWallpaper(selected.assetUrl, selected.video) }
                                val extension = if (selected.video) ".mp4" else imageExtension(selected.assetUrl)
                                val fileName = "pbs_" + System.currentTimeMillis() + extension
                                onApplyWallpaper(bytes, fileName, selected.attribution) { ok, message ->
                                    applying = false
                                    status = message
                                    if (ok) preview = null
                                }
                            } catch (e: Exception) {
                                applying = false
                                status = "Gagal menerapkan wallpaper: " + (e.message ?: e.javaClass.simpleName)
                            }
                        }
''',
'''                        scope.launch {
                            applying = true
                            applyingTitle = selected.title
                            status = if (selected.video) "Mengunduh video dari Pixabay..." else "Mengunduh gambar wallpaper..."
                            preview = null
                            try {
                                val bytes = withContext(Dispatchers.IO) { downloadWallpaper(selected.assetUrl, selected.video) }
                                status = "File siap. Mengirim ke TV dan menunggu konfirmasi Launcher..."
                                val extension = if (selected.video) ".mp4" else imageExtension(selected.assetUrl)
                                val fileName = "pbs_" + System.currentTimeMillis() + extension
                                onApplyWallpaper(bytes, fileName, selected.attribution) { ok, message ->
                                    applying = false
                                    status = message
                                    if (ok) applyingTitle = ""
                                }
                            } catch (e: Exception) {
                                applying = false
                                status = "Gagal menerapkan wallpaper: " + (e.message ?: e.javaClass.simpleName)
                            }
                        }
''',
"close preview and run transfer in foreground state")

# Insert a non-dismissible progress window after the preview dialog. It is a sibling Dialog created
# after the preview, so it is above the gallery window and cannot be hidden behind the preview.
end_anchor = '''
    }
}

@Composable
private fun WallpaperThumbnail'''
progress = '''
    }

    if (applying) {
        Dialog(
            onDismissRequest = { },
            properties = DialogProperties(
                usePlatformDefaultWidth = false,
                dismissOnBackPress = false,
                dismissOnClickOutside = false,
            ),
        ) {
            Surface(
                modifier = Modifier.fillMaxWidth(0.88f),
                shape = RoundedCornerShape(24.dp),
                color = MaterialTheme.colorScheme.surface,
                tonalElevation = 12.dp,
            ) {
                Column(
                    Modifier.padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(14.dp),
                ) {
                    CircularProgressIndicator(Modifier.size(38.dp), strokeWidth = 3.dp)
                    Text(
                        if (applyingTitle.isBlank()) "Menerapkan wallpaper" else "Menerapkan wallpaper",
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                    )
                    if (applyingTitle.isNotBlank()) {
                        Text(applyingTitle, maxLines = 2, overflow = TextOverflow.Ellipsis,
                            style = MaterialTheme.typography.bodyMedium)
                    }
                    LinearProgressIndicator(Modifier.fillMaxWidth())
                    Text(status, style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(
                        "Manager sedang mengunduh, mengirim file ke TV, dan menunggu konfirmasi Launcher. Jangan tutup aplikasi atau putuskan ADB.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
private fun WallpaperThumbnail'''
if s.count(end_anchor) != 1:
    raise RuntimeError("WallpaperStudio progress Dialog insertion anchor mismatch")
s = s.replace(end_anchor, progress, 1)

checks = {
    "Transfer uses a foreground progress Dialog": "if (applying) {" in s and "dismissOnBackPress = false" in s,
    "Progress Dialog shows the current transfer stage": "Text(status" in s and "Mengirim ke TV dan menunggu konfirmasi Launcher" in s,
    "Preview closes before the transfer starts": "applyingTitle = selected.title" in s and "preview = null" in s,
    "Gallery background no longer owns transfer progress": "if (busy) LinearProgressIndicator" in s and "if (busy || applying)" not in s,
    "Gallery cannot be dismissed during transfer": "onDismissRequest = { if (!applying) onDismiss() }" in s,
}
for name, ok in checks.items():
    print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()):
    raise SystemExit(1)
p.write_text(s)
print("PBS CleanYourTV v1.0.12 foreground wallpaper transfer progress patch applied.")
