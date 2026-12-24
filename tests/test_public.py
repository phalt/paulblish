"""public/ at the vault root is copied unchanged to the site root (spec 8.16)."""

from pathlib import Path

import pytest
from click.testing import CliRunner

from paulblish.cli import main

SITE_TOML = '[site]\ntitle = "T"\nbase_url = "https://example.com"\ndescription = "D"\nauthor = "A"\n'
MODES = [(), ("--incremental",)]


def _write(path: Path, data: str | bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)
    return path


@pytest.fixture
def vault(tmp_path):
    root = tmp_path / "vault"
    _write(root / "site.toml", SITE_TOML)
    _write(root / "about.md", "---\npublish: true\ntitle: About\nslug: about\n---\nGenerated page.\n")
    return root


def _build(vault: Path, *args: str, out: Path | None = None) -> tuple[Path, str]:
    out = out or vault.parent / "_site"
    result = CliRunner().invoke(main, ["build", "-s", str(vault), "-o", str(out), *args])
    assert result.exit_code == 0, result.output
    return out, result.output


def test_files_are_copied_byte_for_byte_and_reported(vault):
    data = b"\x00\xff{{ articles }}\r\n"
    _write(vault / "public" / "deep" / "x.bin", data)
    _write(vault / "public" / ".well-known" / "security.txt", "Contact: x")
    out, output = _build(vault)
    assert (out / "deep" / "x.bin").read_bytes() == data
    assert (out / ".well-known" / "security.txt").read_text() == "Contact: x"
    assert "✓ public/.well-known/security.txt → /.well-known/security.txt (public)" in output
    assert "→ _site/deep/x.bin" in output
    assert "warning" not in output


def test_markdown_is_copied_not_rendered(vault):
    text = "---\npublish: true\nslug: note\n---\n[[About]]\n"
    _write(vault / "public" / "note.md", text)
    out, _ = _build(vault)
    assert (out / "note.md").read_text() == text
    assert not (out / "public").exists()
    assert "note" not in (out / "sitemap.xml").read_text()


@pytest.mark.parametrize("name", [".DS_Store", ".env", ".git/config", ".pb-manifest.json"])
def test_hidden_files_are_skipped(vault, name):
    _write(vault / "public" / name, "secret")
    out, output = _build(vault)
    assert f"✗ public/{name} (hidden file)" in output
    assert all(p.read_bytes() != b"secret" for p in out.rglob("*") if p.is_file())


@pytest.mark.parametrize("args", MODES)
def test_replaces_a_generated_file_and_warns_on_every_build(vault, args):
    _write(vault / "public" / "robots.txt", "mine")
    for _ in range(2):
        out, output = _build(vault, *args)
        assert (out / "robots.txt").read_text() == "mine"
        assert "⚠ public/robots.txt: replaces /robots.txt already in the site" in output
        assert "1 warning" in output


@pytest.mark.parametrize("args", MODES)
def test_unchanged_file_does_not_warn_on_the_second_build(vault, args):
    _write(vault / "public" / "humans.txt", "me")
    _build(vault, *args)
    out, output = _build(vault, *args)
    assert (out / "humans.txt").read_text() == "me"
    assert "⚠" not in output


@pytest.mark.parametrize("args", MODES)
def test_deleted_source_leaves_the_output(vault, args):
    robots = _write(vault / "public" / "robots.txt", "mine")
    nested = _write(vault / "public" / "a" / "b" / "c.txt", "c")
    _build(vault, *args)
    robots.unlink()
    nested.unlink()
    out, output = _build(vault, *args)
    assert "User-agent: *" in (out / "robots.txt").read_text()
    assert not (out / "a").exists()
    assert output.count("✗ public/a/b/c.txt (removed from output)") == 1


def test_incremental_rebuilds_a_page_that_was_replaced(vault):
    replacement = _write(vault / "public" / "about" / "index.html", "mine")
    out, _ = _build(vault)
    assert (out / "about" / "index.html").read_text() == "mine"
    replacement.unlink()
    _build(vault, "--incremental")
    assert "Generated page." in (out / "about" / "index.html").read_text()


def test_collisions_with_directories_are_warnings(vault):
    _write(vault / "public" / "about", "file over a directory")
    _write(vault / "public" / "robots.txt" / "x", "directory over a file")
    out, output = _build(vault)
    assert (out / "about" / "index.html").exists()
    assert "User-agent" in (out / "robots.txt").read_text()
    assert "public/about: not copied, /about is a directory in the site" in output
    assert "public/robots.txt/x: not copied, /robots.txt is not a directory in the site" in output


def test_building_into_public_does_not_copy_the_site_into_itself(vault):
    out = vault / "public"
    for _ in range(2):
        _, output = _build(vault, out=out)
        assert "(public)" not in output
    assert (out / "about" / "index.html").exists()


def test_public_as_the_slides_directory_holds_decks(vault):
    _write(vault / "site.toml", SITE_TOML + 'slides_directory = "public"\n')
    _write(vault / "public" / "talk.md", "---\npublish: true\nslug: talk\n---\n# Hi\n")
    out, output = _build(vault)
    assert (out / "public" / "talk" / "index.html").exists()
    assert "(public)" not in output
