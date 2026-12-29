from datetime import datetime
from pathlib import Path

import pytest

from paulblish.models import Article, SiteConfig
from paulblish.renderer import render
from paulblish.templating import PYODIDE_URL, PYODIDE_VERSION, render_article

RUN_BLOCK = "```python run\nprint('hello')\n```"
RUNNABLE = 'class="code-block python-run"'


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


def _page(body_markdown: str, is_home: bool = False) -> str:
    site = SiteConfig(title="T", base_url="https://example.com", description="D", author="A")
    return render_article(_article(body_markdown, is_home), site)


class TestRenderer:
    @pytest.mark.parametrize("lang", ["python", "python3", "py"])
    def test_run_marks_block_as_runnable(self, lang: str):
        html = _article(f"```{lang} run\nx = 1\n```").body_html
        assert RUNNABLE in html
        assert 'class="highlight"' in html

    def test_works_with_title_and_linenos(self):
        html = _article('```python run linenos title="app.py"\nx = 1\n```').body_html
        assert RUNNABLE in html
        assert "highlighttable" in html
        assert 'class="code-lang">app.py<' in html

    @pytest.mark.parametrize(
        "info",
        [
            "python",
            "python running",
            'python title="how to run it"',
            "python title='run'",
            "bash run",
            "javascript run",
        ],
    )
    def test_other_blocks_are_not_runnable(self, info: str):
        html = _article(f"```{info}\nx = 1\n```").body_html
        assert "python-run" not in html
        assert '<div class="code-block"' in html

    def test_no_button_without_javascript(self):
        assert "code-run-btn" not in _article(RUN_BLOCK).body_html

    def test_code_is_escaped(self):
        html = _article('```python run\nx = "</pre><script>"\n```').body_html
        assert "<script>" not in html


class TestTemplate:
    @pytest.mark.parametrize("is_home", [False, True])
    def test_script_included_with_runnable_block(self, is_home: bool):
        html = _page(RUN_BLOCK, is_home)
        assert f'import {{ loadPyodide }} from "{PYODIDE_URL}";' in html
        assert "code-run-btn" in html

    def test_script_omitted_without_runnable_block(self):
        html = _page("```python\nprint('hello')\n```\n\nText about `python-run`.")
        assert "pyodide" not in html
        assert "code-run-btn" not in html

    def test_pyodide_is_not_loaded_with_the_page(self):
        # The import must stay in the inert worker source; it runs on the first click
        before = _page(RUN_BLOCK).split(PYODIDE_URL)[0]
        assert before.rsplit("<script", 1)[1].startswith(' type="text/plain" id="python-worker"')

    def test_exact_version_is_pinned(self):
        assert f"/v{PYODIDE_VERSION}/" in PYODIDE_URL
        assert PYODIDE_VERSION.count(".") == 2
