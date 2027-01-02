from pathlib import Path

import markdown
import pytest
from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://ash84.io/2026/12/31/slug/"


def render(html: str = "", featured_image: str | None = "") -> str:
    template = Environment(loader=FileSystemLoader(ROOT)).get_template(
        "themes/ledger/partials/og-image.html"
    )
    post = {"html": html, "featured_image": featured_image}
    return template.render(post=post, url_path="2026/12/31/slug")


def test_featured_image_wins_over_body_image():
    assert render('<img src="body.jpg" />', "cover.jpg") == BASE + "cover.jpg"


def test_featured_image_absolute_url_is_kept():
    assert render(featured_image="https://cdn.example/a.jpg") == "https://cdn.example/a.jpg"


@pytest.mark.parametrize(
    ("src", "expected"),
    [
        ("photo.jpg", BASE + "photo.jpg"),
        ("my photo.jpg", BASE + "my%20photo.jpg"),
        ("/images/a.jpg", "https://ash84.io/images/a.jpg"),
        ("https://cdn.example/a.jpg", "https://cdn.example/a.jpg"),
        ("http://ash84.net/dead.jpg", ""),
        ("//cdn.example/a.jpg", ""),
        ("data:image/png;base64,AAAA", ""),
    ],
)
def test_first_body_image_is_the_fallback(src, expected):
    html = f'<p>text</p><p><img alt="a" src="{src}" /></p><img src="second.jpg" />'
    assert render(html) == expected


@pytest.mark.parametrize("html", ["", "<p>no image</p>", "<img alt='x'>"])
def test_no_usable_image_renders_nothing(html):
    assert render(html, None) == ""


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=miCuzKluJqE",
        "https://www.youtube.com/watch?app=desktop&v=miCuzKluJqE&t=90s",
        "http://m.youtube.com/watch?v=miCuzKluJqE",
        "https://youtu.be/miCuzKluJqE?t=90",
        "https://www.youtube.com/embed/miCuzKluJqE",
        "https://www.youtube.com/shorts/miCuzKluJqE?feature=share",
        "https://www.youtube.com/live/miCuzKluJqE/",
    ],
)
def test_youtube_video_uses_its_thumbnail(url):
    html = markdown.markdown(f"![키노트|center]({url})")
    assert render(html) == "https://i.ytimg.com/vi/miCuzKluJqE/hqdefault.jpg"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/@LifeOfRiza",
        "https://www.youtube.com/",
        "https://youtu.be/",
        "https://www.youtube.com/watch?v=short",
        "https://youtu.be/abc%22def+12",
    ],
)
def test_youtube_address_without_a_video_renders_nothing(url):
    assert render(f'<img alt="" src="{url}" />') == ""


def test_lookalike_host_is_an_ordinary_image():
    url = "https://youtube.com.example/miCuzKluJqE"
    assert render(f'<img alt="" src="{url}" />') == url


def test_featured_image_wins_over_youtube_video():
    html = '<img alt="" src="https://youtu.be/miCuzKluJqE" />'
    assert render(html, "cover.jpg") == BASE + "cover.jpg"
