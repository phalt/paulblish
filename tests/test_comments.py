"""Comments on highlighted text (spec 8.19): what the build writes, and the pure functions of comments.js."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner

from paulblish.cli import main
from paulblish.comments import COLLECTION, HIDE_COLLECTION, SCOPE

ROOT = Path(__file__).parent.parent
DID = "did:plc:abcdefghijklmnopqrstuvwx"
SITE_TOML = '[site]\ntitle = "T"\nbase_url = "https://example.com/blog"\ndescription = "D"\nauthor = "A"\n'


@pytest.fixture
def vault(tmp_path):
    root = tmp_path / "vault"
    root.mkdir()
    (root / "site.toml").write_text(SITE_TOML + f'comments = "{DID}"\n')
    (root / "Home.md").write_text("---\npublish: true\nslug: home\n---\nHome.\n")
    (root / "about.md").write_text("---\npublish: true\ntitle: About\nslug: about\n---\nText.\n")
    (root / "quiet.md").write_text("---\npublish: true\ntitle: Quiet\nslug: quiet\ncomments: false\n---\nText.\n")
    return root


def _build(vault: Path, *args: str, exit_code: int = 0) -> tuple[Path, str]:
    out = vault.parent / "_site"
    result = CliRunner().invoke(main, ["build", "-s", str(vault), "-o", str(out), *args])
    assert result.exit_code == exit_code, result.output
    return out, result.output


def test_articles_get_comments_unless_they_opt_out(vault):
    out, _ = _build(vault)
    page = (out / "about" / "index.html").read_text()
    assert 'data-site="example.com/blog"' in page  # no scheme, so `pb serve` does not rewrite it
    assert 'data-path="/about/"' in page
    assert f'data-owner="{DID}"' in page
    assert 'class="comments-hint"' in page
    for name in ("quiet/index.html", "index.html", "all/index.html"):
        html = (out / name).read_text()
        assert 'class="comments"' not in html and "comments-hint" not in html


def test_every_script_and_stylesheet_exists(vault):
    out, _ = _build(vault)
    html = (out / "about" / "index.html").read_text() + (out / "comments-sign-in" / "index.html").read_text()
    names = set(re.findall(r"/static/(comments[\w.-]+)", html))
    assert {name.split(".")[0] for name in names} == {"comments", "comments-auth"}
    assert len(names) == 3
    assert all((out / "static" / name).is_file() for name in names)


def test_client_metadata_matches_the_site(vault):
    out, _ = _build(vault)
    data = json.loads((out / "oauth-client-metadata.json").read_text())
    assert data["client_id"] == "https://example.com/blog/oauth-client-metadata.json"
    assert data["redirect_uris"] == ["https://example.com/blog/comments-sign-in/"]
    assert data["scope"] == SCOPE
    assert data["token_endpoint_auth_method"] == "none"
    assert data["dpop_bound_access_tokens"] is True


def test_off_by_default_and_removed_when_turned_off(vault):
    out, _ = _build(vault)
    (vault / "site.toml").write_text(SITE_TOML)
    _build(vault)
    assert not (out / "oauth-client-metadata.json").exists()
    assert not (out / "comments-sign-in").exists()
    assert 'class="comments"' not in (out / "about" / "index.html").read_text()


def test_sign_in_page_is_not_in_the_sitemap(vault):
    out, _ = _build(vault)
    assert "comments-sign-in" not in (out / "sitemap.xml").read_text()


def test_owner_must_be_a_did(vault):
    (vault / "site.toml").write_text(SITE_TOML + 'comments = "paul.example"\n')
    _, output = _build(vault, exit_code=1)
    assert "must be your AT Protocol DID, not 'paul.example'" in output


def test_base_url_must_be_https(vault):
    _, output = _build(vault, "--base-url", "http://localhost:8000", exit_code=1)
    assert "needs a base_url with https://" in output


def test_custom_templates_without_comments_files_turn_comments_off(vault, tmp_path):
    templates = shutil.copytree(ROOT / "templates", tmp_path / "templates")
    (templates / "_comments.html").unlink()
    out, output = _build(vault, "--templates", str(templates))
    assert "comments are off" in output
    assert not (out / "oauth-client-metadata.json").exists()


def test_lexicons_and_script_use_the_same_names():
    script = (ROOT / "templates" / "static" / "comments.js").read_text()
    for nsid in (COLLECTION, HIDE_COLLECTION):
        path = ROOT / "lexicons" / Path(*nsid.split(".")).with_suffix(".json")
        assert json.loads(path.read_text())["id"] == nsid
        assert f'"{nsid}"' in script


# === comments.js ===

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _js(expression: str, *args):
    """Evaluate ``(js, ...args) => expression`` with the module's exports as ``js``."""
    module = (ROOT / "templates" / "static" / "comments.js").as_uri()
    code = (
        f"const js = await import({json.dumps(module)}); const args = {json.dumps(args)};"
        f"console.log(JSON.stringify(({expression})(...args) ?? null));"
    )
    result = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@needs_node
def test_quote_is_found_after_the_text_around_it_changes():
    old = "One cat sat. Two cats sat. The end."
    new = "A new first line. Two cats sat. One cat sat. The end, again."
    found = _js(
        "(a, b) => { const s = a.indexOf('Two'); return js.locate(b, js.describe(a, s, s + 13)); }",
        old,
        new,
    )
    assert new[found["start"] : found["end"]] == "Two cats sat."


@needs_node
def test_context_picks_between_repeated_quotes():
    text = "first: yes. second: yes. third: yes."
    start = text.index("yes", text.index("second"))
    found = _js("(t, s) => js.locate(t, js.describe(t, s, s + 3))", text, start)
    assert found == {"start": start, "end": start + 3}


@needs_node
@pytest.mark.parametrize(("text", "quote"), [("yes yes", {"exact": "yes"}), ("no", {"exact": "yes"})])
def test_ambiguous_or_missing_quote_is_not_placed(text, quote):
    assert _js("(t, q) => js.locate(t, q)", text, quote) is None


PAGE = "https://example.com/a/"
REF = {"uri": "at://did:plc:x/c/1", "cid": "c"}


def _record(**changes) -> dict:
    value = {"subject": PAGE, "text": "Hi", "createdAt": "2026-01-01T00:00:00Z", "target": {"exact": "q"}} | changes
    return {"uri": "at://did:plc:x/c/1", "cid": "c", "did": "did:plc:x", "value": value}


@needs_node
@pytest.mark.parametrize(
    ("changes", "valid"),
    [
        ({}, True),
        ({"target": None, "reply": {"root": REF, "parent": REF}}, True),
        ({"subject": "https://example.com/other/"}, False),
        ({"text": " "}, False),
        ({"text": 5}, False),
        ({"text": "x" * 20_000}, False),
        ({"createdAt": "soon"}, False),
        ({"target": None}, False),
        ({"target": {"exact": 5}}, False),
        ({"target": {"exact": "q", "prefix": 5}}, False),
        ({"reply": "x"}, False),
    ],
)
def test_records_are_validated(changes, valid):
    assert (_js("(r, s) => js.parseComment(r, s)", _record(**changes), PAGE) is not None) == valid


@needs_node
def test_replies_are_in_date_order_and_need_their_first_comment():
    comments = [
        {"uri": "r2", "root": "a", "createdAt": 3},
        {"uri": "lost", "root": "gone", "createdAt": 1},
        {"uri": "r1", "root": "a", "createdAt": 2},
        {"uri": "a", "quote": {}, "createdAt": 1},
    ]
    threads = _js("(c) => js.buildThreads(c).map((t) => [t.root.uri, ...t.replies.map((r) => r.uri)])", comments)
    assert threads == [["a", "r1", "r2"]]


@needs_node
@pytest.mark.parametrize(
    ("labels", "moderated"),
    [
        ([], False),
        ([{"src": "did:mod", "val": "spam"}], True),
        ([{"src": "did:mod", "val": "spam", "neg": True}], False),
        ([{"src": "did:me", "val": "!no-unauthenticated"}], False),
    ],
)
def test_moderation_labels(labels, moderated):
    assert _js("(p) => js.isModerated(p)", {"did": "did:me", "labels": labels}) is moderated


@needs_node
def test_own_recent_changes_win_over_a_late_index():
    uri = f"at://{DID}/{COLLECTION}/"
    old, value = {"uri": uri + "old"}, {"subject": PAGE}
    recent = [
        {"uri": uri + "new", "at": 1_000_000, "cid": "c", "value": value},
        {"uri": uri + "old", "at": 1_000_000},
        {"uri": uri + "expired", "at": 0, "value": value},
        {"uri": uri + "elsewhere", "at": 1_000_000, "value": {"subject": "https://example.com/b/"}},
        {"uri": f"at://{DID}/{HIDE_COLLECTION}/x", "at": 1_000_000, "value": value},
    ]
    options = {"collection": COLLECTION, "subject": PAGE, "now": 1_000_001}
    records = _js("(...a) => js.applyRecent(...a)", [old], recent, options)
    assert records == [{"uri": uri + "new", "cid": "c", "did": DID, "value": value}]
    assert _js("(...a) => js.applyRecent(...a)", [old], recent, options | {"did": "did:plc:other"}) == [old]
