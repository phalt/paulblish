"""Tests for social cards, the share image of each page (8.20)."""

import re
import struct
import xml.etree.ElementTree as ET
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pytest
from click.testing import CliRunner
from fontTools.ttLib import TTFont

from paulblish.cli import main
from paulblish.models import Article, SiteConfig
from paulblish.scanner import _resolve_image
from paulblish.social import (
    BODY_FONT,
    FONTS,
    TEXT_WIDTH,
    TITLE_FONT,
    _font,
    _text_width,
    card_svg,
    render_card,
    summary,
    wrap,
)
from paulblish.templating import DEFAULT_TEMPLATES

SITE = SiteConfig(title="Blog", base_url="https://example.com", description="About things.", author="Tester")
BASE = "https://example.com"
RED_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="63"><rect width="120" height="63" fill="red"/></svg>'
)


def _article(body_html: str = "", description: str = "") -> Article:
    path = Path("post.md")
    return Article(
        path, path, "", "Post", "post", "/post/", datetime(2026, 1, 1), "", description=description, body_html=body_html
    )


def _png_size(data: bytes) -> tuple[int, int]:
    assert data.startswith(b"\x89PNG")
    return struct.unpack(">II", data[16:24])


def _texts(svg: str) -> list[str]:
    return [el.text or "" for el in ET.fromstring(svg).iter("{http://www.w3.org/2000/svg}text")]


class TestWrap:
    def test_lines_fit_and_keep_all_words(self):
        text = "The quick brown fox jumps over the lazy dog " * 5
        lines = wrap(text, BODY_FONT, 32, 10)
        assert len(lines) > 1
        assert all(_text_width(line, BODY_FONT, 32) <= TEXT_WIDTH for line in lines)
        assert " ".join(lines).split() == text.split()

    def test_overflow_ends_in_an_ellipsis_after_a_whole_word(self):
        lines = wrap("alpha beta " * 100, BODY_FONT, 32, 2)
        assert len(lines) == 2
        assert re.search(r"(alpha|beta)…$", lines[-1])
        assert _text_width(lines[-1], BODY_FONT, 32) <= TEXT_WIDTH

    def test_word_wider_than_the_card_is_broken(self):
        lines = wrap("x" * 60, TITLE_FONT, 76, 5)
        assert "".join(lines) == "x" * 60
        assert all(_text_width(line, TITLE_FONT, 76) <= TEXT_WIDTH for line in lines)

    def test_empty(self):
        assert wrap("", BODY_FONT, 32, 3) == []


class TestSummary:
    def test_description_wins(self):
        assert summary(_article("<p>Body.</p>", description="Mine.")) == "Mine."

    def test_opening_paragraphs_as_plain_text(self):
        body = "<h1>No</h1><script>'<p>no</p>'</script><p><img src='a.png'></p><p>A &amp; <em>b</em>.</p><p>Next.</p>"
        assert summary(_article(body)) == "A & b. Next."

    def test_stops_when_there_is_enough(self):
        assert "Last" not in summary(_article(f"<p>{'word ' * 60}</p><p>Last</p>"))

    def test_no_text(self):
        assert summary(_article("<pre>code</pre>")) == ""


class TestCard:
    def test_content_is_escaped(self):
        svg = card_svg("A <b> & c", "Sum & more", "Blog", SITE, tags=["python", "web"], date="01 January 2026")
        texts = _texts(svg)
        for expected in ("A <b> & c", "Sum & more", "Blog", "#python #web", "01 January 2026 · example.com"):
            assert expected in texts

    def test_long_title_shrinks_and_everything_stays_inside(self):
        svg = card_svg("Long title words " * 20, "Summary " * 100, "Blog", SITE)
        assert 'font-size="54"' in svg
        assert max(float(y) for y in re.findall(r'<text x="80" y="([\d.]+)"', svg)) <= 572
        assert any(text.startswith("Summary") for text in _texts(svg))

    def test_tags_that_do_not_fit_are_dropped_whole(self):
        shown = next(t for t in _texts(card_svg("T", "", "Blog", SITE, tags=["abcdefghij"] * 20)) if t.startswith("#"))
        assert set(shown.split()) == {"#abcdefghij"}

    def test_png_is_the_right_size_and_reproducible(self):
        svg = card_svg("Māori", "Text", "Blog", SITE)
        png = render_card(svg)
        assert _png_size(png) == (1200, 630)
        assert png == render_card(svg)
        # The title is really drawn: another one gives other pixels
        assert png != render_card(card_svg("Other", "Text", "Blog", SITE))

    def test_every_font_and_the_picture_are_found(self):
        svg = card_svg("Title", "Text", "Blog", SITE, tags=["tag"])
        # resvg only warns about these: it draws no text, or no picture
        names = {TTFont(BytesIO(_font(name)[0]))["name"].getDebugName(1) for name in FONTS}
        assert set(re.findall(r'font-family="([^"]+)"', svg)) <= names
        for href in re.findall(r'href="([^"]+)"', svg):
            assert (DEFAULT_TEMPLATES / href).is_file()

    def test_characters_outside_the_vendored_fonts(self):
        assert _png_size(render_card(card_svg("日本語 🚀", "", "Blog", SITE))) == (1200, 630)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, ""),
        ("img/a.png", "img/a.png"),
        ("[[a.png]]", "a.png"),
        ("![[a.png|300]]", "a.png"),
        ([["a.png"]], "a.png"),  # image: [[a.png]] without quotes
        ([], ""),
    ],
)
def test_image_property(value, expected):
    assert _resolve_image({"image": value}) == expected


class TestBuild:
    @pytest.fixture
    def vault(self, tmp_path):
        source = tmp_path / "vault"
        source.mkdir()
        (source / "site.toml").write_text(
            f'[site]\ntitle = "Blog"\nbase_url = "{BASE}"\ndescription = "D"\nauthor = "A"\navatar = "me.png"\n'
        )
        (source / "me.png").write_bytes(b"face")
        (source / "red.svg").write_text(RED_SVG)
        (source / "my cover.png").write_bytes(b"cover")
        self.page(source, "Home")
        self.page(source, "post")
        return source

    @staticmethod
    def page(source: Path, name: str, extra: str = "") -> None:
        (source / f"{name}.md").write_text(f"---\npublish: true\nslug: {name.lower()}\n{extra}\n---\nHello there.\n")

    @staticmethod
    def build(source: Path, *args: str) -> tuple[Path, str]:
        out = source.parent / "out"
        result = CliRunner().invoke(main, ["build", "-s", str(source), "-o", str(out), *args])
        assert result.exit_code == 0, result.output
        return out, result.output

    @staticmethod
    def og_image(page: Path) -> str:
        return re.search(r'property="og:image"\s+content="([^"]*)"', page.read_text()).group(1)

    def test_every_article_gets_a_card_and_other_pages_the_site_card(self, vault):
        out, output = self.build(vault)
        assert self.og_image(out / "post/index.html") == f"{BASE}/post/social.png"
        assert _png_size((out / "post/social.png").read_bytes()) == (1200, 630)
        assert "out/post/social.png" in output
        for page in ("index.html", "all/index.html", "404.html"):
            assert self.og_image(out / page) == f"{BASE}/social.png"
        assert _png_size((out / "social.png").read_bytes()) == (1200, 630)

    def test_custom_image_replaces_an_earlier_card(self, vault):
        self.build(vault)
        self.page(vault, "post", "image: my cover.png")
        out, _ = self.build(vault)
        assert self.og_image(out / "post/index.html") == f"{BASE}/assets/my%20cover.png"
        assert (out / "assets/my cover.png").read_bytes() == b"cover"
        assert not (out / "post/social.png").exists()

    def test_custom_svg_becomes_a_png(self, vault):
        self.page(vault, "post", "image: '[[red.svg]]'")
        out, _ = self.build(vault)
        assert self.og_image(out / "post/index.html") == f"{BASE}/post/social.png"
        assert _png_size((out / "post/social.png").read_bytes()) == (1200, 630)

    def test_url_is_used_as_is(self, vault):
        self.page(vault, "post", "image: https://cdn.example.com/a.png")
        out, _ = self.build(vault)
        assert self.og_image(out / "post/index.html") == "https://cdn.example.com/a.png"

    @pytest.mark.parametrize("image", ["gone.png", "gone.svg", "notes.txt", "broken.svg"])
    def test_unusable_image_warns_and_falls_back(self, vault, image):
        (vault / "broken.svg").write_text("not an svg")
        self.page(vault, "post", f"image: {image}")
        out, output = self.build(vault)
        assert "⚠ post.md:" in output
        assert self.og_image(out / "post/index.html") == f"{BASE}/post/social.png"
        assert (out / "post/social.png").is_file()

    def test_home_image_is_used_for_all_pages_that_are_not_articles(self, vault):
        self.page(vault, "Home", "image: my cover.png")
        out, _ = self.build(vault)
        for page in ("index.html", "all/index.html"):
            assert self.og_image(out / page) == f"{BASE}/assets/my%20cover.png"
        assert self.og_image(out / "post/index.html") == f"{BASE}/post/social.png"

    def test_slide_decks_use_the_site_card(self, vault):
        (vault / "slides").mkdir()
        self.page(vault / "slides", "talk")
        out, _ = self.build(vault)
        assert self.og_image(out / "slides/talk/index.html") == f"{BASE}/social.png"

    def test_incremental(self, vault):
        self.page(vault, "drawn", "image: red.svg")
        self.page(vault, "old")
        out, _ = self.build(vault)
        for name in ("post", "drawn", "old"):
            (out / name / "social.png").write_bytes(b"stale")
        self.page(vault, "new")
        (vault / "old.md").unlink()
        self.build(vault, "--incremental")
        assert (out / "post/social.png").read_bytes() == b"stale"  # unchanged: not drawn again
        assert (out / "drawn/social.png").read_bytes() != b"stale"  # the SVG may have changed
        assert (out / "new/social.png").is_file()
        assert not (out / "old").exists()

        (out / "post/social.png").unlink()
        self.build(vault, "--incremental")
        assert (out / "post/social.png").is_file()

    def test_custom_template(self, vault, tmp_path):
        templates = Path(__file__).parent.parent / "templates"
        custom = tmp_path / "templates"
        custom.mkdir()
        for file in templates.glob("*.html"):
            (custom / file.name).write_text(file.read_text())
        out, _ = self.build(vault, "--templates", str(custom))
        default = (out / "post/social.png").read_bytes()
        (custom / "social_card.svg").write_text(RED_SVG)
        self.build(vault, "--templates", str(custom))
        assert (out / "post/social.png").read_bytes() != default
