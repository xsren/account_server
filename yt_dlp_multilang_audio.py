#!/usr/bin/env python3
"""
使用 yt-dlp 找出视频不同语言的音轨，并分别下载为独立音频文件。

示例:
    python yt_dlp_multilang_audio.py "https://www.youtube.com/watch?v=VIDEO_ID"
    python yt_dlp_multilang_audio.py "URL" -o downloads --audio-format mp3
    python yt_dlp_multilang_audio.py "URL" --list-only
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional

import yt_dlp


@dataclass
class AudioTrack:
    language: str
    display_language: str
    format_id: str
    ext: str
    abr: Optional[float]
    asr: Optional[int]
    acodec: str


def normalize_language(language: Optional[str]) -> str:
    if not language:
        return "und"
    normalized = language.strip().lower()
    normalized = re.sub(r"\s+", "-", normalized)
    normalized = re.sub(r"[^a-z0-9._-]", "", normalized)
    return normalized or "und"


def sanitize_for_filename(value: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|]+', "_", value)
    cleaned = re.sub(r"\s+", "_", cleaned).strip("._ ")
    return cleaned or "und"


def score_format(fmt: dict) -> tuple:
    # 优先使用更高音频码率；其后参考总码率和采样率。
    return (
        float(fmt.get("abr") or 0),
        float(fmt.get("tbr") or 0),
        int(fmt.get("asr") or 0),
    )


def collect_best_audio_tracks(info: dict) -> List[AudioTrack]:
    grouped: Dict[str, List[dict]] = {}
    formats = info.get("formats") or []

    for fmt in formats:
        if fmt.get("vcodec") != "none":
            continue

        acodec = fmt.get("acodec")
        if not acodec or acodec == "none":
            continue

        raw_lang = fmt.get("language")
        language = normalize_language(raw_lang if isinstance(raw_lang, str) else None)
        grouped.setdefault(language, []).append(fmt)

    tracks: List[AudioTrack] = []
    for language, candidates in grouped.items():
        best = max(candidates, key=score_format)
        display_language = str(best.get("language") or language)
        tracks.append(
            AudioTrack(
                language=language,
                display_language=display_language,
                format_id=str(best["format_id"]),
                ext=str(best.get("ext") or "audio"),
                abr=float(best["abr"]) if best.get("abr") is not None else None,
                asr=int(best["asr"]) if best.get("asr") is not None else None,
                acodec=str(best.get("acodec") or "unknown"),
            )
        )

    tracks.sort(key=lambda x: x.language)
    return tracks


def print_tracks(tracks: List[AudioTrack]) -> None:
    if not tracks:
        print("未找到可下载的音轨。")
        return

    print("检测到以下语言音轨（每种语言已选最佳音质格式）：")
    print("-" * 90)
    print(f"{'语言':<16}{'format_id':<12}{'编码':<16}{'码率(kbps)':<14}{'采样率(Hz)':<12}{'扩展名'}")
    print("-" * 90)
    for track in tracks:
        abr = f"{track.abr:.1f}" if track.abr is not None else "-"
        asr = str(track.asr) if track.asr is not None else "-"
        print(
            f"{track.display_language:<16}"
            f"{track.format_id:<12}"
            f"{track.acodec:<16}"
            f"{abr:<14}"
            f"{asr:<12}"
            f"{track.ext}"
        )
    print("-" * 90)


def build_probe_opts(args: argparse.Namespace) -> dict:
    opts = {
        "skip_download": True,
        "quiet": not args.verbose,
        "no_warnings": not args.verbose,
        "noplaylist": True,
    }
    if args.proxy:
        opts["proxy"] = args.proxy
    if args.cookies:
        opts["cookiefile"] = args.cookies
    return opts


def download_track(url: str, track: AudioTrack, args: argparse.Namespace) -> None:
    language_label = sanitize_for_filename(track.display_language)
    outtmpl = os.path.join(args.output_dir, f"%(title)s [%(id)s] - {language_label}.%(ext)s")

    opts = {
        "format": track.format_id,
        "outtmpl": outtmpl,
        "noplaylist": True,
        "quiet": False,
        "no_warnings": False,
    }
    if args.proxy:
        opts["proxy"] = args.proxy
    if args.cookies:
        opts["cookiefile"] = args.cookies

    if args.audio_format:
        opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": args.audio_format,
                "preferredquality": args.audio_quality,
            }
        ]

    print(f"\n开始下载语言 [{track.display_language}]，format_id={track.format_id}")
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="使用 yt-dlp 自动识别多语言音轨并分别下载。"
    )
    parser.add_argument("url", help="视频链接")
    parser.add_argument(
        "-o",
        "--output-dir",
        default="downloads",
        help="输出目录（默认: downloads）",
    )
    parser.add_argument(
        "--list-only",
        action="store_true",
        help="只列出可用语言音轨，不下载",
    )
    parser.add_argument(
        "--audio-format",
        choices=["mp3", "m4a", "aac", "opus", "vorbis", "wav", "flac"],
        help="下载后转码音频格式（需要 ffmpeg）",
    )
    parser.add_argument(
        "--audio-quality",
        default="0",
        help="转码质量（传给 ffmpeg，默认 0；仅在 --audio-format 时生效）",
    )
    parser.add_argument(
        "--proxy",
        help="代理地址，例如 http://127.0.0.1:7890",
    )
    parser.add_argument(
        "--cookies",
        help="cookies 文件路径（cookies.txt）",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="输出更多日志",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)

    try:
        with yt_dlp.YoutubeDL(build_probe_opts(args)) as ydl:
            info = ydl.extract_info(args.url, download=False)
    except Exception as exc:
        print(f"获取视频信息失败: {exc}", file=sys.stderr)
        return 1

    tracks = collect_best_audio_tracks(info)
    print_tracks(tracks)

    if not tracks:
        return 2
    if args.list_only:
        return 0

    failed: List[str] = []
    for track in tracks:
        try:
            download_track(args.url, track, args)
        except Exception as exc:
            failed.append(track.display_language)
            print(f"下载语言 [{track.display_language}] 失败: {exc}", file=sys.stderr)

    if failed:
        print(f"\n以下语言下载失败: {', '.join(failed)}", file=sys.stderr)
        return 3

    print("\n全部语言音轨下载完成。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
