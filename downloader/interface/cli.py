import argparse
import os
import sys

# Add project root to import path (so imports always work)
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.metadata import MetadataExtractor
from core.downloader import Downloader


def main():
    parser = argparse.ArgumentParser(
        description="Cross-platform Downloader CLI (YouTube MVP)"
    )
    parser.add_argument("url", nargs="?", help="URL of the video to download")
    parser.add_argument(
        "-p", "--path", default="core/downloads/videos", help="Output folder path"
    )
    parser.add_argument(
        "--preview", action="store_true", help="Only show metadata, do not download"
    )

    args = parser.parse_args()

    # ✅ Interactive prompt if no URL provided
    if not args.url:
        print("\n🎥 Welcome to Multi-Platform Downloader CLI")
        args.url = input("Enter the video URL: ").strip()
        if not args.url:
            print("❌ No URL entered. Exiting.")
            return

    print("\n[1] Extracting video metadata...")

    try:
        extractor = MetadataExtractor()
        raw_info = extractor.extract_raw(args.url)
        cleaned_meta, format_cache = extractor.select_formats(raw_info)

        # Display metadata summary
        print("\n==== VIDEO INFO ====")
        print(f"Title      : {cleaned_meta.get('title')}")
        print(f"Uploader   : {cleaned_meta.get('uploader')}")
        print(f"Duration   : {cleaned_meta.get('duration')}")
        print(f"Uploaded   : {cleaned_meta.get('upload_date')}")
        print(f"Views      : {cleaned_meta.get('views')}")
        print(f"Likes      : {cleaned_meta.get('likes')}")
        print(f"Thumbnail  : {cleaned_meta.get('thumbnail')}")

        print("\n==== AVAILABLE FORMATS ====")
        audio_list = format_cache.get("audio", [])
        if audio_list:
            print("-- Audio formats --")
            for a in audio_list:
                print(f"  - [{a['selector']}] {a['ext']} ({a['size_human']})")

        video_map = format_cache.get("video", {})
        for res in sorted(video_map.keys(), key=lambda x: int(x.rstrip('p')), reverse=True):
            row = video_map[res]
            print(f"{res:<6}: ", end="")
            entries = []
            for container, entry in row.items():
                if not entry:
                    continue
                entries.append(f"{container} -> {entry['selector']} ({entry['size_human']})")
            print("  ".join(entries))

        print("=============================================================\n")

        if args.preview:
            print("Preview mode active. No download performed.")
            return

        # Interactive selector
        chosen = input("Enter selector to download (e.g. 137+140 or 251-0): ").strip()
        if not chosen:
            print("❌ No format selected. Exiting.")
            return

    except Exception as e:
        print(f"[ERROR] Failed to extract metadata: {e}")
        return

    print("\n[2] Downloading selected format...")
    try:
        dl = Downloader(output_dir=args.path)
        dl.download(args.url, chosen)
        print(f"\n✅ Download completed successfully!\nSaved to: {args.path}")
    except Exception as e:
        print(f"[ERROR] Download failed: {e}")


if __name__ == "__main__":
    main()
