"""llms.md at the vault root -> /llms.txt (spec 8.15)."""

import os
from pathlib import Path

import pytest
from click.testing import CliRunner

from paulblish.cli import main
from paulblish.llms import LlmsFile, generate_llms, scan_llms
from paulblish.models import SiteConfig
from paulblish.scanner import scan

SITE = SiteConfig(title="T", base_url="https://example.com", description="D", author="A")
PATH_MAP = {"first post": "/articles/first/", "about": "/about/"}

LLMS_MD = """---
publish: true
---

# My Blog

> About things.

- [[First Post]]: start here

## Articles

{{ articles }}
"""


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _note(title: str, slug: str, date: str, body: str = "Body.", extra: str = "") -> str:
    return f'---\npublish: true\ntitle: "{title}"\nslug: {slug}\ndate: {date}\n{extra}---\n\n{body}\n'


@pytest.fixture
def vault(tmp_path):
    root = tmp_path / "vault"
    _write(
        root / "site.toml",
        '[site]\ntitle = "T"\nbase_url = "https://example.com"\ndescription = "D"\nauthor = "A"\n',
    )
    _write(root / "about.md", _note("About", "about", "2026-01-01"))
    first = _note("First Post", "first", "2026-01-01", extra="description: The first one.\n")
    _write(root / "articles" / "First Post.md", first)
    _write(
        root / "articles" / "deep" / "second.md", _note("Second [new]", "second", "2026-02-01", '"Quoted" & **bold**.')
    )
    _write(root / "articles" / "draft.md", "---\ntitle: Draft\nslug: draft\n---\nSecret.\n")
    _write(root / "llms.md", LLMS_MD)
    return root


def _build(vault: Path, *args: str) -> tuple[Path, str]:
    out = vault.parent / "_site"
    result = CliRunner().invoke(main, ["build", "-s", str(vault), "-o", str(out), *args])
    assert result.exit_code == 0, result.output
    return out, result.output


def _generate(body: str) -> tuple[str, list[str]]:
    return generate_llms(LlmsFile(Path("llms.md"), Path("llms.md"), body), [], SITE, PATH_MAP)


EXPECTED = """# My Blog

> About things.

- [First Post](https://example.com/articles/first/): start here

## Articles

- [Second \\[new\\]](https://example.com/articles/deep/second/): "Quoted" & bold .
- [First Post](https://example.com/articles/first/): The first one.
"""


class TestScan:
    @pytest.mark.parametrize("name", ["llms.md", "LLMs.md", "LLMS.md"])
    def test_filename_is_case_insensitive_and_needs_no_slug(self, tmp_path, name):
        _write(tmp_path / name, LLMS_MD)
        llms, skipped = scan_llms(tmp_path)
        assert llms.relative_path == Path(name)
        assert llms.body_markdown.startswith("# My Blog")
        assert skipped == []

    def test_scan_leaves_the_root_file_alone(self, tmp_path):
        _write(tmp_path / "llms.md", LLMS_MD)
        assert scan(tmp_path) == ([], [])

    def test_in_a_subdirectory_is_an_ordinary_article(self, tmp_path):
        _write(tmp_path / "articles" / "llms.md", _note("LLMs", "llms", "2026-01-01"))
        assert scan_llms(tmp_path) == (None, [])
        assert [a.url_path for a in scan(tmp_path)[0]] == ["/articles/llms/"]

    def test_unpublished_is_skipped_unless_drafts(self, tmp_path):
        _write(tmp_path / "llms.md", "# Draft")
        llms, skipped = scan_llms(tmp_path)
        assert llms is None
        assert [s.reason for s in skipped] == ["publish is not true"]
        assert scan_llms(tmp_path, include_drafts=True)[0] is not None

    def test_bad_frontmatter_is_skipped(self, tmp_path):
        _write(tmp_path / "llms.md", "---\npublish: [\n---\n# x")
        llms, skipped = scan_llms(tmp_path)
        assert llms is None
        assert "failed to parse frontmatter" in skipped[0].reason


class TestGenerate:
    def test_wikilinks_become_absolute_markdown_links(self):
        text, warnings = _generate("[[First Post]] and [[about.md|me]]")
        assert text == "[First Post](https://example.com/articles/first/) and [me](https://example.com/about/)\n"
        assert warnings == []

    def test_dead_wikilink_is_plain_text_with_a_warning(self):
        text, warnings = _generate("See [[Nowhere|this]].")
        assert text == "See this.\n"
        assert warnings == ["llms.md: no published page for [[Nowhere]]"]

    @pytest.mark.parametrize(
        "body",
        [
            "`[[about]]`",
            "```\n[[about]]\n```",
            "~~~md\n`x`\n[[about]]\n~~~",
            "![[about]]",
            "Use {{ articles }} inline.",
        ],
    )
    def test_code_embeds_and_inline_placeholder_are_unchanged(self, body):
        assert _generate(body) == (body + "\n", [])

    def test_wikilink_after_code_still_converts(self):
        assert _generate("`a` [[about]]\n\n```\nx\n```\n\n[[about]]")[0].count("https://example.com/about/") == 2

    def test_no_articles_leaves_no_placeholder(self):
        assert _generate("# T\n\n{{articles}}")[0] == "# T\n"


class TestBuild:
    def test_writes_llms_txt(self, vault):
        out, output = _build(vault)
        assert (out / "llms.txt").read_text(encoding="utf-8") == EXPECTED
        assert "✓ llms.md → /llms.txt" in output
        assert "→ _site/llms.txt" in output

    def test_is_not_a_page(self, vault):
        out, _ = _build(vault)
        assert not (out / "llms").exists()
        for shared in ("sitemap.xml", "feed.xml", "all/index.html"):
            assert "llms" not in (out / shared).read_text().lower()

    def test_no_source_file_no_output(self, vault):
        (vault / "llms.md").unlink()
        out, output = _build(vault)
        assert not (out / "llms.txt").exists()
        assert "llms" not in output

    def test_unpublished_is_reported_and_not_written(self, vault):
        _write(vault / "llms.md", "# Draft")
        out, output = _build(vault)
        assert not (out / "llms.txt").exists()
        assert "✗ llms.md (publish is not true)" in output

    def test_dead_wikilink_warning_is_printed(self, vault):
        _write(vault / "llms.md", LLMS_MD + "\n[[Draft]]\n")
        assert "⚠ llms.md: no published page for [[Draft]]" in _build(vault)[1]

    def test_incremental_output_matches_a_full_build(self, vault):
        _build(vault)
        out, output = _build(vault, "--incremental")
        assert "Building 0 articles" in output
        assert (out / "llms.txt").read_text(encoding="utf-8") == EXPECTED

    def test_incremental_lists_a_new_article(self, vault):
        _build(vault)
        _write(vault / "articles" / "third.md", _note("Third", "third", "2026-03-01"))
        out, _ = _build(vault, "--incremental")
        assert "- [Third](https://example.com/articles/third/): Body.\n- [Second" in (out / "llms.txt").read_text()

    @pytest.mark.parametrize("unpublish", [os.unlink, lambda p: p.write_text("# Draft")])
    def test_incremental_deletes_it_when_removed_or_unpublished(self, vault, unpublish):
        _build(vault)
        unpublish(vault / "llms.md")
        out, _ = _build(vault, "--incremental")
        assert not (out / "llms.txt").exists()
