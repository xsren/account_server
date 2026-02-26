#!/usr/bin/env python3
import argparse
import os
import sys
from collections import defaultdict


def _require_yt_dlp():
    try:
        import yt_dlp  # noqa: F401
    except ImportError:
        sys.stderr.write("yt_dlp is required: pip install -U yt-dlp\n")
        sys.exit(1)


def _best_audio_format(formats):
    ext_score = {
        "m4a": 3,
        "mp4": 2,
        "aac": 2,
        "webm": 1,
        "ogg": 1,
        "opus": 1,
    }

    def score(f):
        tbr = f.get("tbr") or f.get("abr") or 0
        size = f.get("filesize") or f.get("filesize_approx") or 0
        ext = f.get("ext") or ""
        return (tbr, size, ext_score.get(ext, 0))

    return max(formats, key=score)


def _collect_audio_formats(info):
    formats = info.get("formats") or []
    audio_only = []
    for f in formats:
        if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none"):
            audio_only.append(f)
    return audio_only


def _group_by_language(formats):
    groups = defaultdict(list)
    for f in formats:
        lang = f.get("language") or "und"
        groups[lang].append(f)
    return groups


def _build_ydl_opts(args, extra=None):
    opts = {
        "quiet": args.quiet,
        "no_warnings": args.quiet,
        "noplaylist": not args.playlist,
    }
    if args.proxy:
        opts["proxy"] = args.proxy
    if args.cookies:
        opts["cookiefile"] = args.cookies
    if extra:
        opts.update(extra)
    return opts


def _entry_url(entry, fallback_url):
    return entry.get("webpage_url") or entry.get("url") or fallback_url


def _print_languages(groups):
    for lang in sorted(groups):
        fmt = _best_audio_format(groups[lang])
        tbr = fmt.get("tbr") or fmt.get("abr") or 0
        print(f"{lang}: format_id={fmt.get('format_id')} ext={fmt.get('ext')} tbr={tbr}")


def download_multilang_audio(url, args):
    import yt_dlp

    extract_opts = _build_ydl_opts(args, {"skip_download": True})
    with yt_dlp.YoutubeDL(extract_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    entries = []
    if info.get("_type") == "playlist":
        entries = [e for e in info.get("entries") or [] if e]
    else:
        entries = [info]

    if not entries:
        sys.stderr.write("No entries found\n")
        return 2

    os.makedirs(args.output_dir, exist_ok=True)

    for entry in entries:
        entry_title = entry.get("title") or entry.get("id") or "unknown"
        audio_formats = _collect_audio_formats(entry)
        if not audio_formats:
            sys.stderr.write(f"No audio-only formats found for {entry_title}\n")
            continue

        groups = _group_by_language(audio_formats)
        if not groups:
            sys.stderr.write(f"No language-tagged audio formats found for {entry_title}\n")
            continue

        if args.list_only:
            print(f"== {entry_title} ==")
            _print_languages(groups)
            continue

        for lang, lang_formats in sorted(groups.items()):
            best = _best_audio_format(lang_formats)
            format_id = best.get("format_id")
            if not format_id:
                sys.stderr.write(f"Missing format_id for {entry_title} {lang}\n")
                continue

            outtmpl = os.path.join(
                args.output_dir, f"%(title)s.%(id)s.{lang}.%(ext)s"
            )
            dl_opts = _build_ydl_opts(
                args,
                {
                    "format": format_id,
                    "outtmpl": {"default": outtmpl},
                },
            )
            with yt_dlp.YoutubeDL(dl_opts) as ydl:
                ydl.download([_entry_url(entry, url)])

    return 0


def main():
    _require_yt_dlp()

    parser = argparse.ArgumentParser(
        description="Download per-language audio tracks as separate files"
    )
    parser.add_argument("url", help="Video URL")
    parser.add_argument(
        "-o",
        "--output-dir",
        default=".",
        help="Output directory (default: current directory)",
    )
    parser.add_argument(
        "--list-only",
        action="store_true",
        help="Only list languages and best formats",
    )
    parser.add_argument(
        "--playlist",
        action="store_true",
        help="Allow playlist URLs",
    )
    parser.add_argument(
        "--proxy",
        default=None,
        help="Proxy URL, e.g. http://127.0.0.1:7890",
    )
    parser.add_argument(
        "--cookies",
        default=None,
        help="Path to cookies.txt",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Quiet mode",
    )
    args = parser.parse_args()

    return download_multilang_audio(args.url, args)


if __name__ == "__main__":
    raise SystemExit(main())
