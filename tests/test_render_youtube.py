import markdown
import pytest
import render_youtube
from generate_rss import extract_body

VIDEO_ID = "miCuzKluJqE"
EMBED_URL = f"https://www.youtube.com/embed/{VIDEO_ID}"


def to_html(source: str) -> str:
    """Render markdown with the same extensions zvc 0.1.8 uses."""
    return markdown.markdown(source, extensions=["fenced_code", "tables", "nl2br"])


@pytest.mark.parametrize(
    "url",
    [
        f"https://www.youtube.com/watch?v={VIDEO_ID}",
        f"http://youtube.com/watch?app=desktop&v={VIDEO_ID}&list=PL123",
        f"https://m.youtube.com/watch?v={VIDEO_ID}",
        f"https://youtu.be/{VIDEO_ID}?si=tracking",
        f"https://www.youtube.com/embed/{VIDEO_ID}",
        f"https://www.youtube-nocookie.com/embed/{VIDEO_ID}",
        f"https://www.youtube.com/shorts/{VIDEO_ID}",
        f"https://www.youtube.com/live/{VIDEO_ID}/",
    ],
)
def test_build_embed_url_supports_every_address_form(url):
    assert render_youtube.build_embed_url(url) == EMBED_URL


@pytest.mark.parametrize(
    ("query", "start"),
    [("t=90", 90), ("t=90s", 90), ("t=1m30s", 90), ("t=1h2m3s", 3723), ("start=90", 90)],
)
def test_build_embed_url_keeps_start_time(query, start):
    expected = f"{EMBED_URL}?start={start}"

    assert render_youtube.build_embed_url(f"https://youtu.be/{VIDEO_ID}?{query}") == expected


@pytest.mark.parametrize("value", ["abc", "0", "-5", '1"onload=x', "90s90s"])
def test_build_embed_url_drops_invalid_start_time(value):
    assert render_youtube.build_embed_url(f"https://youtu.be/{VIDEO_ID}?t={value}") == EMBED_URL


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/photo.jpg",
        "../../assets/photo.jpg",
        "",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/watch?v=miCuzKluJqE123",
        "https://www.youtube.com/watch",
        "https://www.youtube.com/@LifeOfRiza",
        f"https://img.youtube.com/vi/{VIDEO_ID}/0.jpg",
        f"https://youtube.com.evil.com/watch?v={VIDEO_ID}",
        f"https://evil.com/youtu.be/{VIDEO_ID}",
        f"https://youtube.com@evil.com/watch?v={VIDEO_ID}",
        f"javascript://youtu.be/{VIDEO_ID}",
        "https://[broken",
    ],
)
def test_build_embed_url_rejects_other_addresses(url):
    assert render_youtube.build_embed_url(url) is None


@pytest.mark.parametrize(
    ("alt", "expected"),
    [
        ("", ("", "")),
        ("키노트", ("키노트", "")),
        ("center", ("", "center")),
        ("키노트|center", ("키노트", "center")),
        ("키노트 | right", ("키노트", "right")),
        ("개발자 키노트 left", ("개발자 키노트", "left")),
        ("copyright", ("copyright", "")),
    ],
)
def test_split_alignment(alt, expected):
    assert render_youtube.split_alignment(alt) == expected


def test_render_youtube_replaces_markdown_image_with_player():
    html = to_html(
        f"앞\n\n![키노트|center](https://www.youtube.com/watch?v={VIDEO_ID}&t=90s)\n\n뒤"
    )

    rendered = render_youtube.render_youtube(html)

    assert "<img" not in rendered
    assert f'src="{EMBED_URL}?start=90"' in rendered
    assert 'class="youtube-embed align-center"' in rendered
    assert 'title="키노트"' in rendered
    assert rendered.startswith("<p>앞</p>\n<p><iframe ")
    assert rendered.endswith("</iframe></p>\n<p>뒤</p>")


def test_render_youtube_uses_default_title_and_no_alignment_class():
    rendered = render_youtube.render_youtube(to_html(f"![](https://youtu.be/{VIDEO_ID})"))

    assert 'class="youtube-embed"' in rendered
    assert f'title="{render_youtube.DEFAULT_TITLE}"' in rendered


def test_render_youtube_escapes_title():
    tag = (
        f'<img alt="&quot; onload=&quot;x&quot;&gt;&lt;b&gt;" src="https://youtu.be/{VIDEO_ID}" />'
    )

    rendered = render_youtube.render_youtube(tag)

    assert 'title="&quot; onload=&quot;x&quot;&gt;&lt;b&gt;"' in rendered


@pytest.mark.parametrize(
    "html",
    [
        '<p><img alt="a > b" src="/assets/photo.jpg" /></p>',
        to_html(f"`![](https://youtu.be/{VIDEO_ID})`"),
        to_html(f'```\n<img src="https://youtu.be/{VIDEO_ID}">\n```'),
        f'<iframe width="560" height="315" src="http://www.youtube.com/embed/{VIDEO_ID}"></iframe>',
        f'<a href="https://youtu.be/{VIDEO_ID}">영상</a>',
    ],
)
def test_render_youtube_leaves_other_html_untouched(html):
    assert render_youtube.render_youtube(html) == html


def test_render_youtube_is_idempotent():
    once = render_youtube.render_youtube(to_html(f"![a|right](https://youtu.be/{VIDEO_ID})"))

    assert render_youtube.render_youtube(once) == once


def test_render_pages_rewrites_only_pages_with_videos(tmp_path):
    video = tmp_path / "2027" / "video" / "index.html"
    video.parent.mkdir(parents=True)
    video.write_bytes(f'<p>글</p>\r\n<img alt="" src="https://youtu.be/{VIDEO_ID}" />'.encode())
    plain = tmp_path / "index.html"
    plain.write_bytes(b"<p>a</p>\r\n")

    assert render_youtube.render_pages(tmp_path) == 1

    assert video.read_bytes().startswith("<p>글</p>\r\n<iframe ".encode())
    assert plain.read_bytes() == b"<p>a</p>\r\n"
    assert render_youtube.render_pages(tmp_path) == 0


def test_rss_body_contains_player():
    body = to_html(f"![](https://youtu.be/{VIDEO_ID}?t=90)")
    page = render_youtube.render_youtube(f'<div class="post-content">{body}</div>')

    rss_body = extract_body(page, "https://ash84.io/2027/01/02/video/")

    assert f'src="{EMBED_URL}?start=90"' in rss_body
    assert "<img" not in rss_body
