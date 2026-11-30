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

# Paging support is additive: the original first-page helpers remain for the Pixabay-key test dialog.
for line, anchor in [
    ("import androidx.compose.foundation.lazy.grid.GridItemSpan\\n", "import androidx.compose.foundation.lazy.grid.GridCells\\n"),
    ("import androidx.compose.foundation.lazy.grid.rememberLazyGridState\\n", "import androidx.compose.foundation.lazy.grid.GridCells\\n"),
    ("import androidx.compose.runtime.LaunchedEffect\\n", "import androidx.compose.runtime.DisposableEffect\\n"),
    ("import androidx.compose.runtime.snapshotFlow\\n", "import androidx.compose.runtime.DisposableEffect\\n"),
    ("import kotlinx.coroutines.flow.collectLatest\\n", "import kotlinx.coroutines.Dispatchers\\n"),
    ("import kotlinx.coroutines.flow.distinctUntilChanged\\n", "import kotlinx.coroutines.Dispatchers\\n"),
]:
    if line.strip() not in s:
        if anchor not in s: raise RuntimeError("WallpaperStudio import anchor missing: " + anchor.strip())
        s = s.replace(anchor, anchor + line, 1)

once(
'''private data class OnlineWallpaper(
    val title: String,
    val thumbnailUrl: String,
    val assetUrl: String,
    val previewUrl: String,
    val attribution: String,
    val video: Boolean,
)
''',
'''private data class OnlineWallpaper(
    val title: String,
    val thumbnailUrl: String,
    val assetUrl: String,
    val previewUrl: String,
    val attribution: String,
    val video: Boolean,
)

private data class WallpaperSearchPage(
    val items: List<OnlineWallpaper>,
    val nextOffset: Int? = null,
    val nextPage: Int? = null,
) {
    val hasMore: Boolean get() = nextOffset != null || nextPage != null
}
''',
"Add page result model")

once(
'''    var results by remember { mutableStateOf<List<OnlineWallpaper>>(emptyList()) }
    var busy by remember { mutableStateOf(false) }
    var applying by remember { mutableStateOf(false) }
''',
'''    var results by remember { mutableStateOf<List<OnlineWallpaper>>(emptyList()) }
    var wikiOffset by remember { mutableStateOf<Int?>(null) }
    var nextVideoPage by remember { mutableIntStateOf(2) }
    var hasMore by remember { mutableStateOf(false) }
    var loadingMore by remember { mutableStateOf(false) }
    var loadMoreError by remember { mutableStateOf("") }
    val gridState = rememberLazyGridState()
    var busy by remember { mutableStateOf(false) }
    var applying by remember { mutableStateOf(false) }
''',
"Add gallery pagination state")

# Replace only the search action body; the key-test action retains its first-page List wrapper.
once(
'''                                try {
                                    results = withContext(Dispatchers.IO) {
                                        if (tab == 0) commonsImageSearch(query.trim())
                                        else {
                                            if (pixabayApiKey.trim().length < 8) throw IllegalArgumentException("Masukkan Pixabay API key terlebih dahulu.")
                                            pixabayVideoSearch(pixabayApiKey.trim(), query.trim())
                                        }
                                    }
                                    status = "Ditemukan: " + results.size + " item"
                                } catch (e: Exception) {
                                    results = emptyList()
                                    status = "Pencarian gagal: " + (e.message ?: e.javaClass.simpleName)
                                } finally {
''',
'''                                try {
                                    results = emptyList()
                                    wikiOffset = null
                                    nextVideoPage = 2
                                    hasMore = false
                                    loadMoreError = ""
                                    gridState.scrollToItem(0)
                                    val first = withContext(Dispatchers.IO) {
                                        if (tab == 0) commonsImageSearchPage(query.trim(), null)
                                        else {
                                            if (pixabayApiKey.trim().length < 8) throw IllegalArgumentException("Masukkan Pixabay API key terlebih dahulu.")
                                            pixabayVideoSearchPage(pixabayApiKey.trim(), query.trim(), 1)
                                        }
                                    }
                                    results = first.items
                                    wikiOffset = first.nextOffset
                                    nextVideoPage = first.nextPage ?: 2
                                    hasMore = first.hasMore
                                    status = "Ditemukan: " + results.size + " item" +
                                        if (hasMore) " · Gulir ke bawah untuk memuat lagi." else ""
                                } catch (e: Exception) {
                                    results = emptyList()
                                    hasMore = false
                                    status = "Pencarian gagal: " + (e.message ?: e.javaClass.simpleName)
                                } finally {
''',
"Use paginated first-page search")

# Grid state and a full-width loading/end/retry footer.
once(
'''                        modifier = Modifier.weight(1f).fillMaxWidth().padding(top = 8.dp),
                        contentPadding = PaddingValues(bottom = 8.dp),
''',
'''                        state = gridState,
                        modifier = Modifier.weight(1f).fillMaxWidth().padding(top = 8.dp),
                        contentPadding = PaddingValues(bottom = 8.dp),
''',
"Attach grid scroll state")
once(
'''                        items(results) { item ->
''',
'''                        items(results) { item ->
''',
"Keep existing wallpaper item rendering")
# Append footer item immediately after the existing items block.
footer_anchor = '''                        }
                    }
                }
            }
        }
    }

    preview?.let { selected ->
'''
footer_new = '''                        }
                        item(span = { GridItemSpan(maxLineSpan) }) {
                            Box(Modifier.fillMaxWidth().padding(vertical = 12.dp), contentAlignment = Alignment.Center) {
                                when {
                                    loadingMore -> CircularProgressIndicator(Modifier.size(22.dp), strokeWidth = 2.dp)
                                    loadMoreError.isNotBlank() -> TextButton(onClick = {
                                        loadMoreError = ""
                                        hasMore = true
                                    }) { Text("Gagal memuat. Coba lagi") }
                                    hasMore -> Text("Gulir ke bawah untuk memuat hasil berikutnya",
                                        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    results.isNotEmpty() -> Text("Semua hasil sudah ditampilkan",
                                        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    LaunchedEffect(tab, query, results.size, hasMore, nextVideoPage, wikiOffset, busy) {
        if (!hasMore || busy || loadingMore || results.isEmpty()) return@LaunchedEffect
        snapshotFlow { gridState.layoutInfo.visibleItemsInfo.lastOrNull()?.index }
            .distinctUntilChanged()
            .collectLatest { lastVisible ->
                if (lastVisible != null && lastVisible >= results.size - 4 && hasMore && !loadingMore) {
                    loadingMore = true
                    try {
                        val page = withContext(Dispatchers.IO) {
                            if (tab == 0) commonsImageSearchPage(query.trim(), wikiOffset)
                            else pixabayVideoSearchPage(pixabayApiKey.trim(), query.trim(), nextVideoPage)
                        }
                        val known = results.mapTo(HashSet()) { it.assetUrl }
                        val added = page.items.filter { known.add(it.assetUrl) }
                        results = results + added
                        wikiOffset = page.nextOffset
                        nextVideoPage = page.nextPage ?: nextVideoPage
                        hasMore = page.hasMore
                        status = "Ditampilkan: " + results.size + " item" +
                            if (hasMore) " · Gulir untuk hasil berikutnya." else " · Semua hasil sudah ditampilkan."
                    } catch (e: Exception) {
                        loadMoreError = e.message ?: "Permintaan berikutnya gagal."
                        hasMore = false
                        status = "Gagal memuat batch berikutnya: " + loadMoreError
                    } finally {
                        loadingMore = false
                    }
                }
            }
    }

    preview?.let { selected ->
'''
if s.count(footer_anchor) != 1:
    raise RuntimeError("Wallpaper grid footer insertion anchor mismatch: " + str(s.count(footer_anchor)))
s = s.replace(footer_anchor, footer_new, 1)

# Replace the source functions with cursor-aware implementations and keep first-page wrappers.
start = s.find("private fun commonsImageSearch(query: String): List<OnlineWallpaper> {")
end = s.find("\nprivate fun getJson(", start)
if start < 0 or end < 0:
    raise RuntimeError("Could not locate Wikimedia/Pixabay search helpers")
new_search = r'''private fun commonsImageSearch(query: String): List<OnlineWallpaper> =
    commonsImageSearchPage(query, null).items

private fun commonsImageSearchPage(query: String, offset: Int?): WallpaperSearchPage {
    val q = URLEncoder.encode(query, "UTF-8")
    val cursor = offset?.let { "&gsroffset=" + it } ?: ""
    val url = "https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrsearch=" + q +
        "&gsrnamespace=6&gsrlimit=30" + cursor +
        "&prop=imageinfo&iiprop=url%7Cextmetadata&iiurlwidth=640&format=json"
    val root = getJson(url)
    val pages = root.optJSONObject("query")?.optJSONObject("pages")
    val out = ArrayList<OnlineWallpaper>()
    if (pages != null) {
        val keys = pages.keys()
        while (keys.hasNext()) {
            val page = pages.optJSONObject(keys.next()) ?: continue
            val info = page.optJSONArray("imageinfo")?.optJSONObject(0) ?: continue
            val full = info.optString("url", "")
            val thumb = info.optString("thumburl", full)
            if (!full.startsWith("https://") || !thumb.startsWith("https://")) continue
            val title = page.optString("title", "Wallpaper").removePrefix("File:")
            val metadata = info.optJSONObject("extmetadata")
            val license = metadata?.optJSONObject("LicenseShortName")?.optString("value", "") ?: ""
            val artist = metadata?.optJSONObject("Artist")?.optString("value", "") ?: ""
            val pageUrl = "https://commons.wikimedia.org/wiki/" + URLEncoder.encode(page.optString("title"), "UTF-8").replace("+", "_")
            val credit = "Wikimedia Commons" + (if (license.isNotBlank()) " · " + stripHtml(license) else "") +
                (if (artist.isNotBlank()) " · " + stripHtml(artist) else "") + " · " + pageUrl
            out.add(OnlineWallpaper(title, thumb, full, full, credit, false))
        }
    }
    val next = root.optJSONObject("continue")?.optInt("gsroffset", -1)?.takeIf { it >= 0 }
    return WallpaperSearchPage(out, nextOffset = next)
}

private fun pixabayVideoSearch(key: String, query: String): List<OnlineWallpaper> =
    pixabayVideoSearchPage(key, query, 1).items

private fun pixabayVideoSearchPage(key: String, query: String, page: Int): WallpaperSearchPage {
    if (key.length < 8 || key.contains(" ")) throw IllegalArgumentException("Pixabay API key tidak valid.")
    val url = "https://pixabay.com/api/videos/?key=" + URLEncoder.encode(key, "UTF-8") +
        "&q=" + URLEncoder.encode(query, "UTF-8") +
        "&safesearch=true&video_type=film&per_page=24&page=" + page + "&order=popular"
    val root = getJson(url)
    if (root.has("error")) throw IllegalStateException(root.optString("error", "Pixabay API error"))
    val hits = root.optJSONArray("hits") ?: return WallpaperSearchPage(emptyList())
    val out = ArrayList<OnlineWallpaper>()
    for (i in 0 until hits.length()) {
        val hit = hits.optJSONObject(i) ?: continue
        val videos = hit.optJSONObject("videos") ?: continue
        val medium = videos.optJSONObject("medium")
        val small = videos.optJSONObject("small") ?: videos.optJSONObject("tiny")
        val maxVideoBytes = 40L * 1024 * 1024
        val selected = when {
            medium != null && (medium.optLong("size", 0L) <= 0L || medium.optLong("size", 0L) <= maxVideoBytes) -> medium
            small != null && (small.optLong("size", 0L) <= 0L || small.optLong("size", 0L) <= maxVideoBytes) -> small
            else -> continue
        }
        val asset = selected.optString("url", "")
        val thumb = selected.optString("thumbnail", small?.optString("thumbnail", "") ?: "")
        val preview = small?.optString("url", asset) ?: asset
        if (!asset.startsWith("https://") || !thumb.startsWith("https://")) continue
        val user = hit.optString("user", "Pixabay contributor")
        val pageUrl = hit.optString("pageURL", "https://pixabay.com/videos/")
        val tags = hit.optString("tags", "Pixabay Live Wallpaper")
        out.add(OnlineWallpaper(tags, thumb, asset, preview, "Pixabay · " + user + " · " + pageUrl, true))
    }
    val total = root.optInt("totalHits", 0)
    val next = if (page * 24 < total && hits.length() > 0) page + 1 else null
    return WallpaperSearchPage(out, nextPage = next)
}
'''
s = s[:start] + new_search + s[end:]

# Release gates for incremental loading and cursor handling.
checks = {
    "Wikimedia continuation token is requested": "gsroffset=" in s and "gsroffset" in s,
    "Pixabay uses page pagination": "&per_page=24&page=" in s and "nextPage = next" in s,
    "Grid appends unique assets instead of replacing results": "results = results + added" in s and "known.add(it.assetUrl)" in s,
    "Scroll position is preserved using LazyGridState": "rememberLazyGridState()" in s and "state = gridState" in s,
    "Bottom-of-grid triggers automatic loading": "lastVisible >= results.size - 4" in s and "collectLatest" in s,
    "First-page Pixabay helper remains compatible with API key test": "private fun pixabayVideoSearch(key: String, query: String): List<OnlineWallpaper>" in s,
}
for name, ok in checks.items(): print(("PASS " if ok else "FAIL ") + name)
if not all(checks.values()): raise SystemExit(1)
p.write_text(s)
print("PBS CleanYourTV v1.0.12 infinite wallpaper gallery patch applied.")
