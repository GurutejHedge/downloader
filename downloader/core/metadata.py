import os
import json
import time
from typing import Dict, List, Optional, Tuple

import yt_dlp

CONFIG_DIR = "config"
CACHE_FILE = os.path.join(CONFIG_DIR, "metadata_cache.json")
MAIN_HEIGHTS = [1080, 720, 480, 360, 240]


# ----------------- Helpers -----------------
def ensure_config_dir():
    if not os.path.exists(CONFIG_DIR):
        os.makedirs(CONFIG_DIR, exist_ok=True)


def human_readable_size(size_bytes: Optional[int]) -> str:
    if not size_bytes:
        return "Unknown"
    size = float(size_bytes)
    units = ("B", "KiB", "MiB", "GiB")
    idx = 0
    while size >= 1024.0 and idx < len(units) - 1:
        size /= 1024.0
        idx += 1
    return f"{size:.1f} {units[idx]}"


def format_duration(seconds: Optional[int]) -> str:
    if not seconds:
        return "Live / Unknown"
    h = seconds // 3600
    m = (seconds // 60) % 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def is_audio(f):
    return (f.get("vcodec") in ("none", "N/A", None))


def is_video(f):
    return f.get("vcodec") not in ("none", "N/A", None)


def filesize(f):
    return f.get("filesize") or f.get("filesize_approx") or 0


def get_height(f):
    h = f.get("height")
    if h:
        return h
    res = f.get("resolution")
    if res and "x" in res:
        try:
            return int(res.split("x")[1])
        except:
            return None
    return None


# ----------------- Cache -----------------
def load_cache() -> Dict[str, dict]:
    ensure_config_dir()
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return {}
    return {}


def save_cache(cache: Dict[str, dict]):
    ensure_config_dir()
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Warning: failed to save cache: {e}")


# ----------------- Metadata Extractor -----------------
class MetadataExtractor:
    def __init__(self, cache_enabled: bool = True):
        self.cache_enabled = cache_enabled
        self.cache = load_cache() if cache_enabled else {}

    def extract_raw(self, url: str, force_refresh: bool = False) -> dict:
        if self.cache_enabled and not force_refresh and url in self.cache:
            entry = self.cache[url]
            age = time.time() - entry.get("_last_updated", 0)
            if age < 4 * 3600:  # 4 hours
                return entry

        ydl_opts = {"quiet": True, "skip_download": True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        # compact cache entry
        if self.cache_enabled:
            compact = {
                "id": info.get("id"),
                "title": info.get("title"),
                "uploader": info.get("uploader"),
                "duration": info.get("duration"),
                "upload_date": info.get("upload_date"),
                "view_count": info.get("view_count"),
                "like_count": info.get("like_count"),
                "thumbnail": info.get("thumbnail"),
                "formats": info.get("formats", []),
                "_last_updated": int(time.time())
            }
            self.cache[url] = compact
            save_cache(self.cache)
        return info

    def select_formats(self, info: dict) -> Tuple[dict, dict]:
        formats = info.get("formats", [])
        audio_candidates = [f for f in formats if is_audio(f) and filesize(f)]
        video_candidates = [f for f in formats if is_video(f) and filesize(f)]

        # pick best audio: prioritize opus, then m4a
        audio_priority = ["opus", "m4a", "mp3"]
        best_audio = None
        for ext in audio_priority:
            matches = [a for a in audio_candidates if a.get("ext") == ext]
            if matches:
                best_audio = max(matches, key=lambda x: (x.get("abr") or 0, filesize(x)))
                break
        if not best_audio and audio_candidates:
            best_audio = max(audio_candidates, key=lambda x: (x.get("abr") or 0, filesize(x)))

        # video per resolution
        format_cache = {"audio": [], "video": {}}
        cleaned_formats = []
        for h in MAIN_HEIGHTS:
            key = f"{h}p"
            format_cache["video"][key] = {"mp4": None, "webm": None}

            for container in ["mp4", "webm"]:
                candidates = [
                    f for f in video_candidates if f.get("ext") == container and get_height(f) == h
                ]
                if not candidates:
                    format_cache["video"][key][container] = None
                    continue
                chosen = max(candidates, key=lambda x: filesize(x))
                selector = f"{chosen.get('format_id')}+{best_audio.get('format_id')}" if best_audio else chosen.get('format_id')
                size_bytes = filesize(chosen) + filesize(best_audio) if best_audio else filesize(chosen)
                size_human = human_readable_size(size_bytes)
                format_cache["video"][key][container] = {
                    "selector": selector,
                    "size_bytes": size_bytes,
                    "size_human": size_human,
                    "video_format_id": chosen.get("format_id"),
                    "audio_format_id": best_audio.get("format_id") if best_audio else None
                }
                cleaned_formats.append({
                    "format_id": chosen.get("format_id"),
                    "ext": chosen.get("ext"),
                    "height": h,
                    "resolution": f"{h}p",
                    "size_human": human_readable_size(filesize(chosen)),
                    "format_selector": selector,
                    "paired_audio": best_audio.get("format_id") if best_audio else None
                })

        # audio cache
        format_cache["audio"] = []

        # Pick the best m4a
        best_m4a = next((a for a in audio_candidates if a.get("ext") == "m4a"), None)
        if best_m4a:
            format_cache["audio"].append({
            "selector": f"{best_m4a.get('format_id')}-0",
            "ext": "m4a",
            "size_bytes": filesize(best_m4a),
            "size_human": human_readable_size(filesize(best_m4a)),
            "format_id": best_m4a.get("format_id")
        })

        # Pick the best webm
        best_webm = next((a for a in audio_candidates if a.get("ext") == "webm"), None)
        if best_webm:
            format_cache["audio"].append({
            "selector": f"{best_webm.get('format_id')}-0",
            "ext": "webm",
            "size_bytes": filesize(best_webm),
            "size_human": human_readable_size(filesize(best_webm)),
            "format_id": best_webm.get("format_id")
        })


        cleaned_meta = {
            "title": info.get("title"),
            "uploader": info.get("uploader"),
            "duration": format_duration(info.get("duration")),
            "upload_date": info.get("upload_date"),
            "views": info.get("view_count"),
            "likes": info.get("like_count"),
            "thumbnail": info.get("thumbnail"),
            "best_video": max(video_candidates, key=filesize) if video_candidates else None,
            "best_audio": best_audio,
            "formats": cleaned_formats
        }

        return cleaned_meta, format_cache

    def pretty_print(self, cleaned_meta: dict, format_cache: dict):
        print("\n==== VIDEO INFO ====")
        print(f"Title      : {cleaned_meta.get('title')}")
        print(f"Uploader   : {cleaned_meta.get('uploader')}")
        print(f"Duration   : {cleaned_meta.get('duration')}")
        print(f"Uploaded   : {cleaned_meta.get('upload_date')}")
        print(f"Views      : {cleaned_meta.get('views')}")
        print(f"Likes      : {cleaned_meta.get('likes')}")
        print(f"Thumbnail  : {cleaned_meta.get('thumbnail')}")

        print("\n==== AVAILABLE FORMAT CACHE (resolution -> container -> selector (size)) ====")
        audio_list = format_cache.get("audio") or []
        if audio_list:
            print("-- Best Audio --")
        # Pick best m4a
        best_m4a = next((a for a in audio_list if a["ext"] == "m4a"), None)
        if best_m4a:
            print(f"  - [m4a] {best_m4a['ext']} -> {best_m4a['selector']} ({best_m4a['size_human']})")
        # Pick best webm
        best_webm = next((a for a in audio_list if a["ext"] == "webm"), None)
        if best_webm:
            print(f"  - [webm] {best_webm['ext']} -> {best_webm['selector']} ({best_webm['size_human']})")

        video_map = format_cache.get("video") or {}
        for res in sorted(video_map.keys(), key=lambda x: int(x.rstrip("p")), reverse=True):
            row = video_map[res]
            def label(entry):
                if not entry:
                    return "-"
                return f"{entry['selector']} ({entry['size_human']})"
            mp4_label = label(row.get("mp4"))
            webm_label = label(row.get("webm"))
            print(f"{res:6} : mp4 -> {mp4_label:30} | webm -> {webm_label}")


# ----------------- CLI Test -----------------
if __name__ == "__main__":
    url = input("Enter YouTube URL: ").strip()
    if not url:
        print("No URL provided. Exiting.")
        exit(1)
    me = MetadataExtractor()
    raw_info = me.extract_raw(url)
    cleaned_meta, format_cache = me.select_formats(raw_info)
    me.pretty_print(cleaned_meta, format_cache)
