"""
downloader.py
--------------
Handles the actual media download process.
Integrates with metadata.py and downloads the selected format(s).

Dependencies:
    pip install yt-dlp
"""

import os
from yt_dlp import YoutubeDL


class Downloader:
    def __init__(self, output_dir=None):
        """
        :param output_dir: Base folder to save downloads (default: ./core/downloads/videos)
        """
        if output_dir is None:
            output_dir = os.path.join(os.path.dirname(__file__), "downloads", "videos")
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def download(self, url: str, format_id: str, merge: bool = True):
        """
        Downloads media from the given URL using the selected format ID.

        :param url: The video URL
        :param format_id: The yt-dlp format string (like "137+140" or "251")
        :param merge: Whether to merge video+audio (for formats like "137+140")
        :return: Path to the downloaded file
        """
        print(f"\n[+] Downloading... (format: {format_id})")

        ydl_opts = {
            "outtmpl": os.path.join(self.output_dir, "%(title)s.%(ext)s"),
            "format": format_id,
            "merge_output_format": "mp4" if merge else None,
            "noprogress": False,
            "progress_hooks": [self._hook],
            "quiet": False,
            "ignoreerrors": True,
            "noplaylist": True,
            "writesubtitles": False,
            "writethumbnail": False,
        }

        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            print(f"\n✅ Download completed: {filename}")
            return filename

    @staticmethod
    def _hook(d):
        """
        Progress hook for yt-dlp to show live download status.
        """
        if d['status'] == 'downloading':
            percent = d.get('_percent_str', '').strip()
            speed = d.get('_speed_str', '').strip()
            eta = d.get('eta', '?')
            print(f"\r  → {percent} | {speed} | ETA: {eta}s", end='', flush=True)
        elif d['status'] == 'finished':
            print("\n  → Download finished, now finalizing...")


if __name__ == "__main__":
    # Example standalone test
    test_url = input("Enter video URL: ").strip()
    fmt = input("Enter format ID (e.g., 137+140 for 1080p mp4): ").strip()
    Downloader().download(test_url, fmt)
