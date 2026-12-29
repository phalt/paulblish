from datetime import datetime
from pathlib import Path

import pytest

from paulblish.models import Article, SiteConfig
from paulblish.renderer import render
from paulblish.templating import render_article

SITE = SiteConfig(title="Site", base_url="https://example.com", description="", author="")


def _article(body_markdown: str, is_home: bool = False) -> Article:
    return render(
        Article(
            source_path=Path("/vault/test.md"),
            relative_path=Path("test.md"),
            path_prefix="",
            title="Test",
            slug="test",
            url_path="/test/",
            date=datetime(2026, 1, 1),
            body_markdown=body_markdown,
            is_home=is_home,
        )
    )


def _ids(body_markdown: str) -> list[str]:
    return [h.id for h in _article(body_markdown).toc]


def test_h1_to_h3_are_listed_in_order():
    article = _article("# One\n\n## Two\n\n### Three\n\n#### Four\n\n## Five")
    assert [(h.level, h.text, h.id) for h in article.toc] == [
        (1, "One", "one"),
        (2, "Two", "two"),
        (3, "Three", "three"),
        (2, "Five", "five"),
    ]
    assert '<h3 id="three">Three</h3>' in article.body_html
    assert "<h4>Four</h4>" in article.body_html


def test_headings_in_code_are_ignored():
    assert _ids("## Real\n\n```python\n# comment\n```\n\n```html embed\n<h2>Tool</h2>\n```") == ["real"]


@pytest.mark.parametrize(
    ("heading", "text", "heading_id"),
    [
        ("What's *new* in `pb`?", "What's new in pb?", "whats-new-in-pb"),
        (
            "See [[Page|the page]] and [a link](https://example.com)",
            "See the page and a link",
            "see-the-page-and-a-link",
        ),
        ("A ==marked== word", "A marked word", "a-marked-word"),
        ("M\u0101ori - caf\u00e9", "M\u0101ori - caf\u00e9", "m\u0101ori-caf\u00e9"),
        ("!!!", "!!!", "section"),
    ],
)
def test_heading_text_and_id(heading, text, heading_id):
    [entry] = _article(f"## {heading}").toc
    assert (entry.text, entry.id) == (text, heading_id)


def test_ids_are_unique():
    assert _ids("## Setup\n\n## Setup\n\n## Setup 1\n\n## Setup") == ["setup", "setup-1", "setup-1-1", "setup-2"]


def test_ids_used_by_the_page_are_not_taken():
    tool = '```html embed\n<output id="result"></output>\n```'
    assert _ids(f"## Result\n\n{tool}\n\n## Python worker") == ["result-1", "python-worker-1"]


def test_rendering_twice_does_not_repeat_entries():
    article = _article("## One\n\n## Two")
    assert len(render(article).toc) == 2


def test_page_links_to_each_heading():
    page = render_article(_article("## One & <b>two</b>\n\n### Three"), SITE)
    assert '<li class="toc-depth-0"><a href="#one-two">One &amp; two</a></li>' in page
    assert '<li class="toc-depth-1"><a href="#three">Three</a></li>' in page


@pytest.mark.parametrize(("body", "is_home"), [("No headings", False), ("## Only one", False), ("## A\n\n## B", True)])
def test_pages_without_a_table_of_contents(body, is_home):
    assert 'class="toc"' not in render_article(_article(body, is_home), SITE)
