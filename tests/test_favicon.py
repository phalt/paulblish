"""Tests for emoji favicon support."""

import struct
from datetime import datetime
from pathlib import Path

import pytest
from click.testing import CliRunner

from paulblish import favicon
from paulblish.cli import main
from paulblish.config import load_config
from paulblish.favicon import build_favicon, ico
from paulblish.models import Article, SiteConfig
from paulblish.writer import write


def _make_article(slug: str = "post", is_home: bool = False) -> Article:
    return Article(
        source_path=Path(f"/vault/{slug}.md"),
        relative_path=Path(f"{slug}.md"),
        path_prefix="",
        title="A Post",
        slug=slug,
        url_path="/" if is_home else f"/{slug}/",
        date=datetime(2026, 3, 15),
        body_markdown="",
        body_html="<p>Content.</p>",
        is_home=is_home,
    )


class TestEmojiFaviconConfig:
    def test_emoji_favicon_defaults_to_empty(self, tmp_path):
        (tmp_path / "site.toml").write_text(
            '[site]\ntitle = "T"\nbase_url = "http://x"\ndescription = "D"\nauthor = "A"\n'
        )
        config, _ = load_config(tmp_path)
        assert config.emoji_favicon == ""

    def test_emoji_favicon_loaded_from_toml(self, tmp_path):
        (tmp_path / "site.toml").write_text(
            '[site]\ntitle = "T"\nbase_url = "http://x"\ndescription = "D"\nauthor = "A"\nemoji_favicon = "🚀"\n'
        )
        config, _ = load_config(tmp_path)
        assert config.emoji_favicon == "🚀"

    def test_emoji_favicon_loaded_from_home_md(self, tmp_path):
        (tmp_path / "Home.md").write_text(
            "---\n"
            "publish: true\n"
            'title: "T"\nbase_url: "http://x"\ndescription: "D"\nauthor: "A"\n'
            'emoji_favicon: "🦊"\n'
            "---\n\n# Hi\n"
        )
        config, _ = load_config(tmp_path)
        assert config.emoji_favicon == "🦊"


class TestEmojiFaviconRendering:
    def test_favicon_link_emitted_when_set(self, tmp_path):
        site = SiteConfig(title="T", base_url="https://example.com", description="D", author="A", emoji_favicon="🚀")
        write([_make_article(is_home=True)], tmp_path, site=site)
        html = (tmp_path / "index.html").read_text()
        assert 'rel="icon"' in html
        assert "data:image/svg+xml" in html
        assert "🚀" in html

    def test_favicon_link_absent_when_unset(self, tmp_path):
        site = SiteConfig(title="T", base_url="https://example.com", description="D", author="A")
        write([_make_article(is_home=True)], tmp_path, site=site)
        html = (tmp_path / "index.html").read_text()
        assert 'rel="icon"' not in html

    def test_favicon_link_present_on_article_pages(self, tmp_path):
        site = SiteConfig(title="T", base_url="https://example.com", description="D", author="A", emoji_favicon="🦊")
        write([_make_article("post")], tmp_path, site=site)
        html = (tmp_path / "post" / "index.html").read_text()
        assert 'rel="icon"' in html
        assert "🦊" in html


def _png(size: int) -> bytes:
    """Enough of a PNG for the tests: the signature and the size."""
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", size, size)


@pytest.fixture
def emoji_font(monkeypatch):
    """Draw without fonts: CI machines may have no emoji font."""
    monkeypatch.setattr(favicon, "_draw", lambda emoji, size, tile=False: _png(size) + emoji.encode())


@pytest.fixture
def vault(tmp_path):
    source = tmp_path / "vault"
    (source / "slides").mkdir(parents=True)
    (source / "site.toml").write_text(
        '[site]\ntitle = "T"\nbase_url = "https://example.com/blog"\ndescription = "D"\nauthor = "A"\n'
        'emoji_favicon = "🚀"\n'
    )
    (source / "Home.md").write_text("---\npublish: true\nslug: home\ntitle: Home\n---\n\nHi\n")
    (source / "slides" / "talk.md").write_text("---\npublish: true\nslug: talk\ntitle: Talk\n---\n\n# Hi\n")
    return source


def _build(source: Path, *args: str) -> tuple[Path, str]:
    output = source.parent / "_site"
    result = CliRunner().invoke(main, ["build", "-s", str(source), "-o", str(output), *args])
    assert result.exit_code == 0, result.output
    return output, result.output


class TestBitmapFavicon:
    def test_ico_holds_every_png(self):
        images = {16: _png(16), 48: _png(48) + b"more"}
        data = ico(images)
        assert struct.unpack_from("<HHH", data) == (0, 1, 2)
        for i, (size, png) in enumerate(images.items()):
            width, height, _, _, _, bits, length, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
            assert (width, height, bits) == (size, size, 32)
            assert data[offset : offset + length] == png

    def test_draw_gives_a_png_of_the_size(self):
        png = favicon._draw("<&", 32, tile=True)
        assert png.startswith(b"\x89PNG")
        assert struct.unpack_from(">II", png, 16) == (32, 32)

    @pytest.mark.usefixtures("emoji_font")
    def test_pages_and_decks_link_to_the_files(self, vault):
        output, _ = _build(vault)
        assert (output / "favicon.ico").read_bytes().startswith(b"\0\0\1\0\3\0")
        assert struct.unpack_from(">II", (output / "apple-touch-icon.png").read_bytes(), 16) == (180, 180)
        for page in ("index.html", "slides/talk/index.html"):
            html = (output / page).read_text()
            assert '<link rel="icon" href="https://example.com/blog/favicon.ico"' in html
            assert '<link rel="apple-touch-icon" href="https://example.com/blog/apple-touch-icon.png">' in html
            assert "data:image/svg+xml,<svg" not in html

    @pytest.mark.usefixtures("emoji_font")
    def test_incremental_build_writes_the_files(self, vault):
        output, _ = _build(vault)
        (output / "favicon.ico").unlink()
        _build(vault, "--incremental")
        assert (output / "favicon.ico").is_file()

    @pytest.mark.usefixtures("emoji_font")
    def test_public_file_wins(self, vault):
        (vault / "public").mkdir()
        (vault / "public" / "favicon.ico").write_bytes(b"mine")
        output, _ = _build(vault)
        assert (output / "favicon.ico").read_bytes() == b"mine"

    def test_warning_and_svg_icon_when_no_font_has_the_emoji(self, vault, monkeypatch):
        monkeypatch.setattr(favicon, "_draw", lambda emoji, size, tile=False: b"blank")
        output, log = _build(vault)
        assert "no font on this machine can draw 🚀" in log
        assert not (output / "favicon.ico").exists()
        assert "data:image/svg+xml,<svg" in (output / "index.html").read_text()

    def test_nothing_written_when_unset(self, tmp_path):
        site = SiteConfig(title="T", base_url="https://example.com", description="D", author="A")
        assert build_favicon(tmp_path, site) == ([], [])
        assert not site.bitmap_favicon
        assert list(tmp_path.iterdir()) == []
