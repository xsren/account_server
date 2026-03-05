#!/usr/bin/env python3
"""Download all available language audio tracks from a YouTube video."""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

from yt_dlp import YoutubeDL


@dataclass
class AudioTrack:
    language: str
    format_id: str
    ext: str
    abr: float
    tbr: float
    note: str


def safe_name(value: str) -> str:
    value = value.strip()
    if not value:
        return "unknown"
    value = re.sub(r"[\\/:*?\"<>|]+", "_", value)
    return value


def lang_key(fmt: dict) -> str:
    language = fmt.get("language") or fmt.get("language_preference")
    if isinstance(language, str) and language.strip():
        return language.strip()
    # Some streams do not expose language; use note as fallback.
    note = fmt.get("format_note")
    if isinstance(note, str) and note.strip():
        return note.strip()
    return "unknown"


def is_audio_only(fmt: dict) -> bool:
    return fmt.get("vcodec") == "none" and fmt.get("acodec") not in (None, "none")


def score_format(fmt: dict) -> tuple:
    abr = fmt.get("abr") or 0
    tbr = fmt.get("tbr") or 0
    asr = fmt.get("asr") or 0
    filesize = fmt.get("filesize") or fmt.get("filesize_approx") or 0
    return (abr, tbr, asr, filesize)


def collect_tracks(info: dict, all_variants: bool) -> List[AudioTrack]:
    formats = [fmt for fmt in info.get("formats", []) if is_audio_only(fmt)]
    if not formats:
        return []

    if all_variants:
        selected = formats
    else:
        by_lang: Dict[str, dict] = {}
        for fmt in formats:
            key = lang_key(fmt)
            prev = by_lang.get(key)
            if prev is None or score_format(fmt) > score_format(prev):
                by_lang[key] = fmt
        selected = list(by_lang.values())

    tracks: List[AudioTrack] = []
    for fmt in selected:
        tracks.append(
            AudioTrack(
                language=lang_key(fmt),
                format_id=str(fmt["format_id"]),
                ext=str(fmt.get("ext") or "m4a"),
                abr=float(fmt.get("abr") or 0),
                tbr=float(fmt.get("tbr") or 0),
                note=str(fmt.get("format_note") or ""),
            )
        )
    tracks.sort(key=lambda x: (x.language.lower(), -x.abr, -x.tbr, x.format_id))
    return tracks


def print_tracks(tracks: Iterable[AudioTrack]) -> None:
    print("发现的音频轨道：")
    for idx, track in enumerate(tracks, start=1):
        print(
            f"{idx:02d}. 语言={track.language} | format_id={track.format_id} "
            f"| ext={track.ext} | abr={track.abr:g} | tbr={track.tbr:g} | note={track.note}"
        )


def build_common_opts(args: argparse.Namespace) -> dict:
    opts = {
        "retries": 3,
        "fragment_retries": 3,
        "extractor_args": {"youtube": {"player_client": ["android", "web"]}},
    }
    if args.cookies:
        opts["cookiefile"] = args.cookies
    if args.user_agent:
        opts["http_headers"] = {"User-Agent": args.user_agent}
    return opts


def fetch_info(url: str, common_opts: dict) -> dict:
    opts = {"quiet": True, "skip_download": True, "no_warnings": True}
    opts.update(common_opts)
    with YoutubeDL(opts) as ydl:
        return ydl.extract_info(url, download=False)


def download_tracks(
    url: str,
    out_dir: str,
    tracks: List[AudioTrack],
    restrict_filenames: bool,
    common_opts: dict,
) -> None:
    os.makedirs(out_dir, exist_ok=True)
    for track in tracks:
        language_tag = safe_name(track.language)
        print(f"\n开始下载：语言={track.language}, format_id={track.format_id}")
        ydl_opts = {
            "format": track.format_id,
            "outtmpl": os.path.join(
                out_dir,
                f"%(title)s [%(id)s] [{language_tag}] [%(format_id)s].%(ext)s",
            ),
            "quiet": False,
            "noprogress": False,
            "restrictfilenames": restrict_filenames,
            "nooverwrites": True,
        }
        ydl_opts.update(common_opts)
        with YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="下载 YouTube 视频中所有可用语言的音频轨道。"
    )
    parser.add_argument("url", help="YouTube 视频链接")
    parser.add_argument(
        "-o",
        "--output",
        default="downloads_audio_tracks",
        help="输出目录（默认：downloads_audio_tracks）",
    )
    parser.add_argument(
        "--all-variants",
        action="store_true",
        help="下载所有音频变体（同一语言的多码率/多格式也会全部下载）",
    )
    parser.add_argument(
        "--list-only",
        action="store_true",
        help="仅列出可下载语言与 format_id，不执行下载",
    )
    parser.add_argument(
        "--restrict-filenames",
        action="store_true",
        help="使用更安全的 ASCII 文件名",
    )
    parser.add_argument(
        "--cookies",
        help="cookies 文件路径（遇到机器人验证时建议提供）",
    )
    parser.add_argument(
        "--user-agent",
        help="可选：自定义 User-Agent",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    common_opts = build_common_opts(args)
    try:
        info = fetch_info(args.url, common_opts)
    except Exception as exc:
        print(f"获取视频信息失败：{exc}", file=sys.stderr)
        if not args.cookies:
            print(
                "提示：可通过 --cookies /path/to/cookies.txt 传入浏览器导出的 YouTube cookies。",
                file=sys.stderr,
            )
        return 1

    tracks = collect_tracks(info, all_variants=args.all_variants)
    if not tracks:
        print("未找到可下载的音频轨道。", file=sys.stderr)
        return 2

    title = info.get("title") or "unknown"
    print(f"视频标题：{title}")
    print(f"轨道数量：{len(tracks)}")
    print_tracks(tracks)

    if args.list_only:
        return 0

    download_tracks(
        args.url,
        out_dir=args.output,
        tracks=tracks,
        restrict_filenames=args.restrict_filenames,
        common_opts=common_opts,
    )
    print("\n全部音频轨道下载完成。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
