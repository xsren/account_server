#!/usr/bin/env python3
# coding: utf-8
"""
Fetch YouTube transcript interface content with youtube-transcript-api.
"""

from __future__ import annotations

import argparse
import json
import re
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from youtube_transcript_api import NoTranscriptFound, TranscriptsDisabled, VideoUnavailable, YouTubeTranscriptApi


def extract_video_id(video: str) -> str:
    """Extract video id from a YouTube URL or return id directly."""
    video = (video or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", video):
        return video

    parsed = urlparse(video)
    if not parsed.netloc:
        raise ValueError("Invalid video input. Expected YouTube URL or video id.")

    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]

    if host == "youtu.be":
        vid = parsed.path.strip("/").split("/")[0]
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid or ""):
            return vid

    if host.endswith("youtube.com"):
        if parsed.path == "/watch":
            vid = parse_qs(parsed.query).get("v", [""])[0]
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
                return vid

        # /shorts/<id> or /embed/<id>
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in {"shorts", "embed"}:
            vid = parts[1]
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
                return vid

    raise ValueError("Could not extract a valid YouTube video id.")


def _transcript_to_dict(transcript) -> Dict:
    return {
        "languageCode": transcript.language_code,
        "language": transcript.language,
        "isGenerated": transcript.is_generated,
        "isTranslatable": transcript.is_translatable,
        "translationLanguages": transcript.translation_languages,
    }


def get_youtube_transcript(video: str, language_codes: Optional[List[str]] = None) -> Dict:
    """
    Return transcript interface content for a YouTube video.

    Output fields:
      - video_id
      - selected_track
      - available_tracks
      - transcript_raw_data (list of snippets)
      - transcript_text (joined plain text)
    """
    video_id = extract_video_id(video)
    api = YouTubeTranscriptApi()

    try:
        transcript_list = api.list(video_id)
    except TranscriptsDisabled as exc:
        raise ValueError("Transcripts are disabled for this video.") from exc
    except VideoUnavailable as exc:
        raise ValueError("Video is unavailable.") from exc
    except Exception as exc:
        raise ValueError("Failed to retrieve transcript list: %s" % str(exc)) from exc

    available_tracks = [_transcript_to_dict(t) for t in transcript_list]
    if not available_tracks:
        raise ValueError("This video has no available subtitles/transcript.")

    preferred_languages = [code.strip() for code in (language_codes or []) if code and code.strip()]
    if not preferred_languages:
        preferred_languages = ["zh-Hans", "zh", "en"]

    try:
        selected = transcript_list.find_transcript(preferred_languages)
    except NoTranscriptFound:
        selected = next(iter(transcript_list))

    fetched = selected.fetch()
    raw_data = fetched.to_raw_data()
    transcript_text = "\n".join(
        x.get("text", "").strip()
        for x in raw_data
        if x.get("text", "").strip()
    )

    return {
        "video_id": video_id,
        "selected_track": _transcript_to_dict(selected),
        "available_tracks": available_tracks,
        "transcript_raw_data": raw_data,
        "transcript_text": transcript_text,
    }


def _parse_languages(languages: str) -> List[str]:
    if not languages:
        return []
    return [x.strip() for x in languages.split(",") if x.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch YouTube transcript content.")
    parser.add_argument("video", help="YouTube video url or 11-char video id")
    parser.add_argument(
        "--languages",
        default="zh-Hans,zh,en",
        help="Comma separated language preference list. Default: zh-Hans,zh,en",
    )
    args = parser.parse_args()

    data = get_youtube_transcript(args.video, _parse_languages(args.languages))
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
