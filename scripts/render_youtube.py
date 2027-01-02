#!/usr/bin/env python3
"""Turn YouTube images in the built pages into embedded players.

zvc renders `![alt](https://www.youtube.com/watch?v=ID)` as an <img>, which browsers show
as a broken image. This step replaces those tags with an <iframe>; every other byte of the
page stays as it was. Runs right after `zvc build` so the RSS feed picks up the result.
"""

from __future__ import annotations

import re
import sys
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DOCS_DIR = Path("docs")
DEFAULT_TITLE = "YouTube video player"
YOUTUBE_HOSTS = frozenset(
    {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "youtube-nocookie.com",
        "www.youtube-nocookie.com",
    }
)
SHORT_HOST = "youtu.be"
ID_PATH_PREFIXES = frozenset({"embed", "shorts", "live"})

# Quoted attribute values may contain ">", so they are matched as a unit.
IMG_TAG_RE = re.compile(r"""<img\b(?:[^>"']|"[^"]*"|'[^']*')*>""", re.IGNORECASE)
VIDEO_ID_RE = re.compile(r"[A-Za-z0-9_-]{11}")
START_TIME_RE = re.compile(
    r"(?:(?P<hours>[0-9]{1,3})h)?(?:(?P<minutes>[0-9]{1,4})m)?(?:(?P<seconds>[0-9]{1,6})s?)?"
)
ALIGNMENT_RE = re.compile(r"(?:^|[|\s])(?P<alignment>left|center|right)\s*$")


class ImageAttributeParser(HTMLParser):
    """Collect the unescaped attributes of a single <img> tag."""

    def __init__(self) -> None:
        super().__init__()
        self.attributes: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.attributes = {name: value or "" for name, value in attrs}


def parse_start_seconds(value: str) -> int:
    """Seconds for `90`, `90s` or `1h2m3s`; 0 when the value is not a start time."""
    match = START_TIME_RE.fullmatch(value)
    if not match:
        return 0
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def build_embed_url(url: str) -> str | None:
    """Embed URL rebuilt from the video ID and start time; None when not a YouTube video."""
    try:
        parts = urlsplit(url.strip())
        host = parts.hostname
    except ValueError:
        return None
    if parts.scheme not in {"http", "https"}:
        return None

    query = parse_qs(parts.query)
    match host, [segment for segment in parts.path.split("/") if segment]:
        case str(), [video_id] if host == SHORT_HOST:
            pass
        case str(), ["watch"] if host in YOUTUBE_HOSTS:
            video_id = query.get("v", [""])[0]
        case str(), [prefix, video_id] if host in YOUTUBE_HOSTS and prefix in ID_PATH_PREFIXES:
            pass
        case _:
            return None
    if not VIDEO_ID_RE.fullmatch(video_id):
        return None

    start_value = (query.get("t") or query.get("start") or [""])[0]
    start = parse_start_seconds(start_value)
    embed_url = f"https://www.youtube.com/embed/{video_id}"
    return f"{embed_url}?start={start}" if start else embed_url


def split_alignment(alt: str) -> tuple[str, str]:
    """Split `description|center` into (description, alignment); alignment may be ''."""
    match = ALIGNMENT_RE.search(alt)
    if not match:
        return alt.strip(), ""
    return alt[: match.start()].rstrip("| \t\r\n").strip(), match["alignment"]


def render_image_tag(tag: str) -> str:
    """Return the player for a YouTube <img>, or the tag unchanged."""
    parser = ImageAttributeParser()
    parser.feed(tag)
    embed_url = build_embed_url(parser.attributes.get("src", ""))
    if embed_url is None:
        return tag

    title, alignment = split_alignment(parser.attributes.get("alt", ""))
    css_class = f"youtube-embed align-{alignment}" if alignment else "youtube-embed"
    return (
        f'<iframe class="{css_class}" width="560" height="315" src="{embed_url}"'
        f' title="{escape(title or DEFAULT_TITLE)}" frameborder="0"'
        ' allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope;'
        ' picture-in-picture; web-share"'
        ' referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>'
    )


def render_youtube(html: str) -> str:
    """Replace every YouTube <img> in a page with an embedded player."""
    return IMG_TAG_RE.sub(lambda match: render_image_tag(match.group()), html)


def render_pages(docs_dir: Path = DOCS_DIR) -> int:
    """Rewrite the built pages in place and return how many changed."""
    changed = 0
    for path in sorted(docs_dir.rglob("*.html")):
        # Bytes, not read_text(): universal newlines would rewrite CRLF pages.
        html = path.read_bytes().decode("utf-8")
        rendered = render_youtube(html)
        if rendered != html:
            path.write_bytes(rendered.encode("utf-8"))
            changed += 1
    return changed


def main() -> int:
    if not DOCS_DIR.is_dir():
        print(f"youtube: {DOCS_DIR}/ not found, run `zvc build` first", file=sys.stderr)
        return 1
    print(f"youtube: {render_pages()} pages updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
