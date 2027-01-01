# CLAUDE.md

## Project Overview

Paulblish (`pb`) is a CLI tool that converts an Obsidian vault directory into a static HTML site for GitHub Pages deployment. See `spec.md` for the full specification.

## Reference Project

All structural decisions (layout, tooling, conventions) follow [phalt/clientele](https://github.com/phalt/clientele). When in doubt about "how should this be structured?" — do it the way clientele does it.

## Project Conventions

- **Package layout:** Flat layout with `paulblish/` at repo root (not `src/`).
- **Dependency management:** `uv` for everything. `uv.lock` committed. `.python-version` pinning Python version.
- **Build backend:** `hatchling` in `pyproject.toml`.
- **Linting/formatting:** `ruff` configured in `pyproject.toml` under `[tool.ruff]`. Line length 120, target Python 3.13.
- **Tests:** `pytest` in `tests/` at repo root. Fixtures in `tests/fixtures/`.
- **Makefile:** `make install`, `make test`, `make lint`, `make format`, `make clean`.

## Key Rules

- **Every implementation change must include tests.** Before marking a phase step as done, either confirm existing test coverage is sufficient and adapt it, or write new tests. No untested code gets checked off.

- `_site/` is NOT in `.gitignore` — it is committed and deployed.
- `site.toml` is required in the source directory. Missing = exit code 1 with clear error.
- Articles require `publish: true` in YAML frontmatter to be included.
- Directory structure of the source vault is preserved in output URL paths.
- `Home.md` (case-insensitive) at source root maps to `output/index.html`.
- `llms.md` (case-insensitive) at source root maps to `output/llms.txt`. It is not an article.
- `public/` at source root is copied unchanged to `output/`, last, so its files win over generated ones.
- Templates use `{{ article.body_html | safe }}` — the `| safe` filter is mandatory.
- The `<div class="article-body">` wrapper must not be removed — it's the CSS styling hook.
- CLI output must show every `.md` file as picked up or skipped with reason.

## Development Commands

```bash
make install        # uv sync
make test           # uv run pytest
make lint           # uv run ruff check .
make format         # uv run ruff format .
make clean          # rm -rf _site/ + __pycache__ + egg-info
uv run pb build -s /path/to/vault -o ./_site   # build the site
```

## Implementation Progress

Current phase: **Phase 8 — Extra Features**

After completing each phase action, check it off in `spec.md` (change `- [ ]` to `- [x]`) and update the current phase note here if the phase changes.

## Architecture

Build pipeline sequence: validate source -> validate config -> load config -> scan (articles + decks) -> report scan -> build path map -> render -> collect assets -> social images -> favicon -> render decks -> copy assets -> template -> generate listings -> generate CNAME -> write -> report.

Key modules:

- `cli.py` — click entry point
- `config.py` — SiteConfig loading + site.toml validation
- `models.py` — Article and SiteConfig dataclasses
- `scanner.py` — directory walk, frontmatter parsing, filtering
- `renderer.py` — markdown-it-py setup + plugin chain
- `linker.py` — path lookup table, wikilink resolution
- `assets.py` — asset discovery, copy, path rewriting
- `templating.py` — Jinja2 environment setup + render
- `writer.py` — output directory creation + file writing
- `manifest.py` — incremental build manifest (load/save `.pb-manifest.json`)
- `llms.py` — root `llms.md` -> `/llms.txt` (see spec 8.15): wikilinks and the `{{ articles }}` list, no HTML rendering
- `public.py` — copies `public/` to the site root (see spec 8.16)
- `plugins/toc.py` — ids for h1-h3 and `Article.toc` (see spec 8.18), shown by `templates/_toc.html`
- `social.py` — share images (see spec 8.20): draws `templates/social_card.svg` per article, saved as PNG with resvg; the
  frontmatter `image` replaces it. Runs before templating and before decks, which read `site.social_image`.
- `favicon.py` — `/favicon.ico` and `/apple-touch-icon.png` from `emoji_favicon` (see spec 8.23), drawn before
  templating and decks. Uses only `paulblish/fonts/noto-color-emoji.woff2`: on macOS resvg draws system emoji as "?" boxes
- `templates/static/images/` — the pictures of the theme (see spec 6.1). Each animated AVIF needs a WebP of its first frame
  in the same size, and only plays outside `prefers-reduced-motion: reduce`.
- `comments.py` — OAuth client metadata for comments (see spec 8.19). The feature itself is `templates/static/comments.js`;
  `comments-auth.js` is generated: edit `vendor/comments-auth/` and run its build. Record schemas are in `lexicons/`.
- `cv/` — CV pages (see spec 8.14): `layout: cv` files split into intro, main column and sidebar (`build.py`), written
  as a web page (`templates/cv_page.html`) and a one-page A4 PDF via WeasyPrint (`templates/cv.html`). Both share
  `templates/_cv.html` and `templates/static/cv.css`. The web page never gets the phone number.
- `slides/` — slide decks in the Obsidian Advanced Slides format (see spec 8.13): a line-for-line port of the plugin's
  markdown processors (`preprocessor.py`, `processors.py`, `properties.py`, `jsre.py`), reveal.js `slidify`
  (`slidify.py`), the deck build (`build.py`) and CDN pins (`runtime.py`). `templates/deck.html` + `templates/reveal/`.

## Runnable Python

- ` ```python run ` blocks (see spec 8.17): `renderer.py` only adds the class `python-run`; `templates/_python.html`
  adds the Run button and runs the code with Pyodide in a Web Worker. The version is pinned in `templating.py`.

## Slide Decks

- The port must stay output-identical to Advanced Slides: `tests/test_slides_parity.py` replays the plugin's jest
  snapshots. Keep JavaScript semantics (`jsre.py`) when touching processors, even where upstream looks buggy.
- The runtime loads from pinned jsDelivr URLs with SRI hashes (`paulblish/slides/runtime.py`); `templates/reveal/`
  vendors only the plugin's own themes and `layout.css`. Don't edit vendored files (see its `VENDOR.md`).
