#!/usr/bin/env python3
import argparse

from . import extractor


def main():
    """Haupteinstiegspunkt der Befehlszeilenschnittstelle für Stream-Extraktion und Video-Downloads.

    Input:
        Keine (liest Argumente aus sys.argv über argparse).

    Was passiert:
        1. Prüfung / Validierung: Definiert Befehle ('extract', 'sidx-download', 'hls-download') und parst CLI-Flags.
        2. Kernverarbeitung / Logik / Seiteneffekte:
           - 'extract': Löst Host-Adapter auf, gibt Stream-URLs und Ranges aus oder startet den kombinierten Audio/Video-Download.
           - 'sidx-download': Lädt segmentierte Medien über SIDX-Indizes parallel herunter.
           - 'hls-download': Lädt eine HLS-Master-Playlist und deren Segmente herunter und remuxt das Ergebnis via FFmpeg.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt Ergebnis-Dateipfade oder Fehlermeldungen auf der Konsole aus bzw. zeigt die Hilfe bei ungültigen Befehlen an.

    Output:
        None.
    """
    p = argparse.ArgumentParser(prog="video_dl")
    sub = p.add_subparsers(dest="cmd")

    ext = sub.add_parser("extract", help="Extract info or download a video")
    ext.add_argument("url", help="Video URL")
    ext.add_argument(
        "--itag",
        type=int,
        default=None,
        nargs="?",
        help="Target itag for video stream (YouTube). Omit to auto-select",
    )
    ext.add_argument(
        "--download", action="store_true", help="Download and merge audio+video"
    )
    ext.add_argument(
        "--output", default="downloads", help="Output directory for downloads"
    )
    ext.add_argument(
        "--referer", help="Referer header to send for authenticated streams"
    )
    ext.add_argument(
        "--cookies", help="Path to cookies.txt (Netscape) or raw Cookie header string"
    )
    ext.add_argument(
        "--container",
        choices=["mkv", "mp4"],
        default="mkv",
        help="Container for merged output (mkv or mp4)",
    )

    sidx = sub.add_parser(
        "sidx-download", help="Download media referenced by SIDX indexRange"
    )
    sidx.add_argument("url", help="Media URL (fMP4)")
    sidx.add_argument(
        "--index-start", type=int, required=True, help="indexRange start byte"
    )
    sidx.add_argument(
        "--index-end", type=int, required=True, help="indexRange end byte"
    )
    sidx.add_argument("--output-file", default="out.mkv", help="Output file path")
    sidx.add_argument(
        "--concurrency", type=int, default=4, help="Parallel download concurrency"
    )
    sidx.add_argument(
        "--retries", type=int, default=3, help="Retries per chunk on failure"
    )
    sidx.add_argument(
        "--verify-hash",
        action="store_true",
        help="Enable ETag/sha256 verification for downloaded chunks",
    )

    hls = sub.add_parser(
        "hls-download", help="Download HLS master/variant and transmux to .mkv"
    )
    hls.add_argument("--master-url", help="Master playlist URL (m3u8)", required=True)
    hls.add_argument(
        "--variant-index",
        type=int,
        default=None,
        help="Variant index to select (default: 0)",
    )
    hls.add_argument(
        "--output-file", default="hls_out.mkv", help="Output file for transmuxed result"
    )
    hls.add_argument(
        "--concurrency", type=int, default=4, help="Parallel download concurrency"
    )
    hls.add_argument(
        "--retries", type=int, default=3, help="Retries per segment on failure"
    )
    hls.add_argument(
        "--verify-hash",
        action="store_true",
        help="Enable verification for segments when supported",
    )
    hls.add_argument(
        "--referer", help="Referer header to send for authenticated streams"
    )
    hls.add_argument(
        "--cookies", help="Path to cookies.txt (Netscape) or raw Cookie header string"
    )
    hls.add_argument(
        "--container",
        choices=["mkv", "mp4"],
        default="mkv",
        help="Output container for transmux (mkv or mp4)",
    )

    args = p.parse_args()
    if args.cmd == "extract":
        print("URL:", args.url)
        adapter = extractor.get_host_adapter(args.url)
        if not adapter:
            print("No host adapter available for URL")
            return

        if args.download:
            print("Downloading...")
            # pass referer/cookies/container to adapter if supported
            try:
                out = adapter.download_and_merge(
                    args.url,
                    output_dir=args.output,
                    referer=args.referer,
                    cookies=args.cookies,
                    container=args.container,
                )
            except TypeError:
                # fallback for adapters that don't accept the new signature
                out = adapter.download_and_merge(args.url, output_dir=args.output)
            if out:
                print("Saved:", out)
            else:
                print("Download failed")
        else:
            info_url = adapter.get_stream_url(args.url, args.itag)
            print(
                "Stream URL (short):", (info_url[:120] + "...") if info_url else "none"
            )
            ranges = adapter.get_ranges(args.url, args.itag)
            print("Ranges:", ranges)
    elif args.cmd == "sidx-download":
        print("Downloading referenced segments via SIDX...")
        print(
            f"URL: {args.url}  index_range: {args.index_start}-{args.index_end}  output: {args.output_file}"
        )
        try:
            ok = extractor.download_stream_using_sidx(
                args.url,
                args.index_start,
                args.index_end,
                args.output_file,
                concurrency=args.concurrency,
                retries=args.retries,
                verify_hash=args.verify_hash,
            )
            if ok:
                print("Saved:", args.output_file)
            else:
                print("Download failed")
        except Exception as e:
            print("Download error:", e)
    elif args.cmd == "hls-download":
        print("HLS download requested...")
        from . import hls as hls_mod

        try:
            out = hls_mod.download_hls(
                args.master_url,
                variant_index=args.variant_index,
                output_file=args.output_file,
                concurrency=args.concurrency,
                retries=args.retries,
                verify_hash=args.verify_hash,
                referer=args.referer,
                cookies=args.cookies,
                container=args.container,
            )
            if out:
                print("Saved:", out)
            else:
                print("HLS download/transmux failed")
        except Exception as e:
            print("HLS error:", e)
    else:
        p.print_help()


if __name__ == "__main__":
    main()
