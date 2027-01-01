# Paulblish 📖

[![Python 3.14](https://img.shields.io/badge/python-3.14-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A CLI tool that converts an Obsidian vault (or any directory of markdown files) into a static HTML site with a 1980s space anime look, ready for deployment to GitHub Pages.

## What is this?

Paulblish (`pb`) takes a directory of markdown files — such as an [Obsidian](https://obsidian.md) vault — and generates a complete static HTML site from it. The generated output is committed directly to the repo and deployed via GitHub Pages. Your source vault lives on your machine; only the HTML output is in version control.

The project follows the [file over app](https://stephango.com/file-over-app) philosophy. Your content stays in plain markdown, and the site generator is just a tool you run locally.

## Quick Start

```sh
git clone https://github.com/phalt/paulblish.git
cd paulblish
make install
uv run pb build --source ~/obsidian/blog --output ./_site
git add _site/
git commit -m "Rebuild site"
git push
```

## Installation

Clone the repo and install dependencies using `uv`:

```sh
git clone https://github.com/phalt/paulblish.git
cd paulblish
make install
```

[CV pages](#cv-pages) are rendered to PDF with [WeasyPrint](https://weasyprint.org), which needs the pango library: `brew install pango` on macOS, `apt install libpango-1.0-0 libpangoft2-1.0-0` on Debian or Ubuntu. Sites without a CV build without it.

## Usage

### `pb build`

Build the static site from a source directory.

```sh
uv run pb build --source ~/obsidian/blog --output ./_site
```

| Flag | Default | Description |
| --- | --- | --- |
| `--source`, `-s` | `.` (cwd) | Path to the markdown source directory. Must contain a `site.toml`. |
| `--output`, `-o` | `./_site` | Path to write generated HTML. |
| `--base-url` | _(from site.toml)_ | Base URL for absolute links (overrides `site.toml`). |
| `--templates` | _(bundled defaults)_ | Path to a custom Jinja2 templates directory. |
| `--drafts` | `false` | Include articles without `publish: true`. |
| `--incremental` | `false` | Only rebuild articles whose source file has changed since the last build. See [Incremental Builds](#incremental-builds). |

### `pb clean`

Remove the output directory.

```sh
uv run pb clean --output ./_site
```

| Flag | Default | Description |
| --- | --- | --- |
| `--output`, `-o` | `./_site` | Path to the built site directory to remove. |

### `pb serve`

Serve the built site locally for preview.

```sh
uv run pb serve --output ./_site
uv run pb serve --output ./_site --port 9000
```

| Flag | Default | Description |
| --- | --- | --- |
| `--output`, `-o` | `./_site` | Path to the built site directory to serve. |
| `--port`, `-p` | `8000` | Port to listen on. |

### `pb pdf`

Render one [CV](#cv-pages) to PDF, whether or not it has `publish: true`. Nothing is written to `_site/` and no `site.toml` is needed.

```sh
uv run pb pdf ~/obsidian/blog/cv/cv-anthropic.md --output ~/Desktop
```

| Flag | Default | Description |
| --- | --- | --- |
| `--output`, `-o` | `.` (cwd) | Directory to write the PDF to. The filename is the CV's `pdf_name`. |
| `--templates` | _(bundled defaults)_ | Path to a custom Jinja2 templates directory. |

## Site Configuration

Site configuration is loaded from one of two sources, tried in order:

1. **`site.toml`** — a TOML file in the root of your source directory (preferred).
2. **`Home.md` frontmatter** — YAML frontmatter fields in `Home.md` at the source root (useful for Obsidian users where `.toml` files are inconvenient).

If `site.toml` is present it takes priority. If neither source is found, or the required fields are missing, `pb build` exits with an error:

```text
Error: No site configuration found in <source directory>
       Either create a site.toml file or add site config fields to your Home.md frontmatter:

         title, base_url, description, author
```

### Method 1: `site.toml`

Create `site.toml` in the root of your source directory:

```toml
[site]
title       = "My Blog"
base_url    = "https://yourusername.github.io/yourrepo"
description = "A blog about things."
author      = "Your Name"
cname       = ""   # optional — your custom domain, e.g. "blog.example.com"
avatar      = ""   # optional — relative path to a square image for the home page
github      = ""   # optional — GitHub profile URL
bluesky     = ""   # optional — Bluesky profile URL
email       = ""   # optional — email address
kofi        = ""   # optional — Ko-fi page ID, e.g. "A6W12AL86B"
comments    = ""   # optional — your AT Protocol DID, turns on comments
emoji_favicon = "" # optional — an emoji for the site icon, e.g. "🚀"
```

### Method 2: `Home.md` frontmatter

Add the config fields to the YAML frontmatter of your `Home.md`:

```yaml
---
publish: true
title: "My Blog"
base_url: "https://yourusername.github.io/yourrepo"
description: "A blog about things."
author: "Your Name"
cname: ""    # optional
avatar: ""   # optional
kofi: ""     # optional
---
```

### Fields

| Field | Required | Description |
| --- | --- | --- |
| `title` | yes | Site title shown in `<title>` and the nav bar |
| `base_url` | yes | Absolute base URL (e.g. `https://user.github.io/repo`) |
| `description` | yes | Short site description for `<meta>` tags |
| `author` | yes | Author name shown in footer and meta |
| `cname` | no | Custom domain — writes a `CNAME` file to the output root |
| `avatar` | no | Path to a square image shown on the home page |
| `github` | no | GitHub profile URL — icon in nav and footer |
| `bluesky` | no | Bluesky profile URL — icon in nav and footer |
| `email` | no | Email address — `mailto:` icon in nav and footer |
| `kofi` | no | Ko-fi page ID (the part after `ko-fi.com/`) — coffee icon in nav and footer, plus a "Support me on Ko-fi" button in the footer. No Ko-fi JavaScript is loaded. |
| `comments` | no | Your AT Protocol DID, e.g. `did:plc:…`. Turns on comments on highlighted text. See [Comments](#comments). |
| `emoji_favicon` | no | An emoji for the site icon. The build draws `/favicon.ico` and `/apple-touch-icon.png` from it with [Noto Color Emoji](https://fonts.google.com/noto/specimen/Noto+Color+Emoji), which is included (SIL Open Font License). To use your own files, put them in [`public/`](#public-files) with the same names. |
| `slides_directory` | no | Folder of slide decks (default `slides`). Read from `Home.md` frontmatter even when you use `site.toml`. See [Slide Decks](#slide-decks). |
| `slides_css` | no | Stylesheet path(s) added to every deck: one path, comma-separated, or a list. Read from `Home.md` frontmatter even when you use `site.toml`. |

## Frontmatter Schema

Only files with `publish: true` in their frontmatter are included in the build.

```yaml
---
publish: true                    # required — must be true to be included
title: "Article Title"           # optional — derived from first H1 or filename if absent
slug: "article-title"            # required — used as the URL segment; also accepts `permalink`
date: 2026-03-15                 # optional — used for sorting; falls back to file mtime
tags: [python, tooling]          # optional — list of strings; generates /tags/{tag}/ pages
description: "A short summary."  # optional — shown in article header and listings
image: "images/cover.png"        # optional — share image, see Social Cards
---
```

Files missing a `slug` (or `permalink`) are skipped with a clear reason in the build output.

## Directory Structure

The source directory path of each file is preserved in the output URL:

| Source file | Output path | URL |
| --- | --- | --- |
| `foo.md` | `_site/foo/index.html` | `/foo/` |
| `articles/foo.md` | `_site/articles/foo/index.html` | `/articles/foo/` |
| `articles/deep/bar.md` | `_site/articles/deep/bar/index.html` | `/articles/deep/bar/` |
| `Home.md` | `_site/index.html` | `/` |
| `public/robots.txt` | `_site/robots.txt` | `/robots.txt` (see [Public Files](#public-files)) |
| `llms.md` | `_site/llms.txt` | `/llms.txt` (see [llms.txt](#llmstxt)) |

## The Home File

A file named `Home.md` (case-insensitive) at the root of your source directory becomes the site index page at `/`.

The home page renders with:

- The site title in large lettering
- An optional avatar image (configured via `site.avatar` in `site.toml`)
- The body content of `Home.md`

If no `Home.md` is present or it is not published, the index page falls back to a generated article listing.

## Deployment

The deployment workflow is: **build locally → commit `_site/` → push → GitHub Actions deploys**.

There is no build step in CI. You build the site on your machine and commit the generated HTML.

### Steps

1. Build the site locally:

   ```sh
   uv run pb build --source ~/obsidian/blog --output ./_site
   ```

2. Commit the output:

   ```sh
   git add _site/
   git commit -m "Rebuild site"
   git push
   ```

3. In your GitHub repo settings, go to **Settings → Pages** and set the source to **GitHub Actions**.

The included `deploy.yml` workflow triggers on any push to `main` that touches `_site/**` and deploys the directory to GitHub Pages.

### Base URL patterns

The `base_url` in your `site.toml` controls how all internal links and asset paths are generated. The correct value depends on how your site is hosted.

#### Pattern 1: GitHub Pages without a custom domain

Your site lives at `https://username.github.io/reponame/`. Set `base_url` to the full path including the repo name:

```toml
base_url = "https://username.github.io/reponame"
```

#### Pattern 2: GitHub Pages with a custom domain (CNAME)

When you use a CNAME, your site is served from the root of your domain. Set `base_url` to just the domain — no trailing slash, no path suffix:

```toml
base_url    = "https://blog.example.com"
cname       = "blog.example.com"
```

#### Testing locally

`pb serve` handles this automatically. On every `pb build`, a small metadata file (`.pb-meta.json`) is written to the output directory recording the `base_url` that was used. When you then run `pb serve`, the server reads that file and rewrites all occurrences of `base_url` in HTML and XML responses to an empty string before sending them to the browser. Internal paths like `/articles/foo/` are not affected.

```sh
uv run pb build --source ~/obsidian/blog --output ./_site  # build once with production base_url
uv run pb serve                                            # works locally without any rebuild
```

The production `_site/` files themselves are never modified; rewriting happens only in-flight during serving.

### Custom Domain

Set `cname` in your `site.toml`:

```toml
cname = "blog.example.com"
```

This writes a `CNAME` file to `_site/CNAME` on every build. GitHub Pages reads the CNAME from the published directory root — no manual setup needed beyond pointing your DNS.

## Slide Decks

Presentations written for the Obsidian [Advanced Slides](https://github.com/MSzturc/obsidian-advanced-slides) plugin publish as part of the site, with the same format, themes and behaviour as the plugin's browser view.

```
vault/
├── Home.md          # slides_directory: "slides"   slides_css: "slides/my-theme.css"
└── slides/
    ├── my-talk.md   # publish: true → /slides/my-talk/
    └── my-theme.css
```

- Each file in the slides directory with `publish: true` becomes `/slides/<slug>/` (slug from `slug`/`permalink`, else the filename). `/slides/` lists every deck, and the nav gets a "Slides" link.
- Write decks exactly as for Advanced Slides: `---` and `--` separators, `note:` speaker notes (press <kbd>S</kbd>), `<!-- slide bg="..." -->` and `<!-- element class="..." -->` annotations, `<grid drag="..." drop="...">`, `+` fragment lists, templates, callouts, maths, ` ```chart `, and any reveal.js option or `theme` / `highlightTheme` / `css` in frontmatter.
- Images and stylesheets follow the article asset rules (found anywhere in the vault, copied to `/assets/`). `[[Wikilinks]]` link to the published article or deck.
- Mermaid diagrams are drawn with [Pele](https://pele.run), like on article pages.
- Chart series use the plugin's colours unless the deck's CSS sets `--chart-color-1`, `--chart-color-2` and so on (one per series, in order). Line charts draw their lines in the series colour.
- Speaker notes are part of the published page.
- Decks are in `sitemap.xml`, but not in the RSS feed or article listings.

reveal.js and its plugins load from jsDelivr, pinned to the versions in the plugin's 1.20.0 release and integrity-checked. The plugin's own themes and layout CSS are vendored in `templates/reveal/` (see `VENDOR.md` there) and copied to `_site/static/reveal/` when you have decks. The chalkboard, menu, pointer and timer plugins and the `mattropolis` theme are not included.

## Social Cards

When you share an article on Bluesky, Mastodon or similar, the link shows a card with the article's title, a summary, its tags and its date. The build writes one for every article, next to the page: `/articles/post/social.png`. The summary is the `description`, or the opening paragraphs if there is none.

To use your own image instead, set `image` in the frontmatter:

```yaml
image: images/cover.png          # a file in your vault, found the same way as images in the text
image: "[[cover.svg]]"           # an Obsidian link; an SVG is converted to PNG
image: https://example.com/a.png # or a URL
```

1200×630 pixels is the best size. The image is only used for sharing: it is not shown in the article. If the file is missing, the build prints a warning and uses the generated card.

All other pages (home, listings, tags, CVs, slide decks) share one site card, `/social.png`, with the site title and description. Set `image` in `Home.md` to replace it.

To change the design, copy `templates/social_card.svg` to your own `--templates` directory and edit it. Social sites do not accept SVG share images, so the build saves the card as a PNG. `social_card.webp` is the picture behind the text; to use your own picture, put it in the SVG as a `data:` URI.

After the first upgrade, run a full build (without `--incremental`), so that every page links to its new card.

## Table of Contents

An article with two or more `#`, `##` or `###` headings gets a table of contents in the left margin on wide screens (1200px and up). It needs no configuration. Each heading also has an `id`, so you can link straight to a section: `## Getting started` is `#getting-started`.

## Comments

Readers can select text in an article and comment on it. They sign in with Bluesky or another AT Protocol account, and each comment is stored in the reader's own account. You need no server and no database.

To turn comments on, set `comments` to your DID in the [site configuration](#site-configuration). A DID is the permanent ID of your account. To find it, search for your handle on [pdsls.dev](https://pdsls.dev). `base_url` must start with `https://`.

```toml
comments = "did:plc:abcdefghijklmnopqrstuvwx"
```

- **Wide windows** show the threads in the right margin. Narrower windows show a numbered dot under the text.
- **Start a comment** by selecting text, or with the button that shows beside the paragraph under the mouse.
- **Hide a comment:** sign in below any article with the account in `comments`. Each comment then has a Hide button. You still see hidden comments, and you can show them again.
- **Moderation:** new comments show immediately. Comments from accounts with a Bluesky moderation label do not show.
- **Delay:** you see your own comment immediately. Other readers see it when the public index lists it, which can take a short time.
- **Edited articles:** when the text of a comment is no longer in the article, the thread moves below the article.
- **One article without comments:** add `comments: false` to its frontmatter.
- **Moved articles:** comments belong to the URL of the article. If the URL changes, they do not show.

To try it locally, run `pb serve` and open `http://127.0.0.1:8000`, not `localhost`. Comments that you post there are real, and belong to the published URL.

Reading uses three public services: [Constellation and Slingshot](https://www.microcosm.blue/), which are community projects, and the Bluesky API. If one is down, the article shows a short message in place of comments.

## Runnable Python

Add `run` to a Python code block to give it a **Run** button:

````markdown
```python run title="Squares"
squares = [n * n for n in range(5)]
print(sum(squares))
squares
```
````

The code runs in the reader's browser with [Pyodide](https://pyodide.org). It works in articles, tools and `Home.md`, but not in slide decks or CVs.

- Python (about 6 MB) downloads on the first click, not when the page loads.
- Blocks on the same page share variables, like notebook cells. **Stop** ends the code and resets Python.
- The output shows prints, errors and the value of the last expression.
- Packages that [ship with Pyodide](https://pyodide.org/en/stable/usage/packages-in-pyodide.html), such as numpy and pandas, install when you import them. For other pure-Python packages, use micropip:

  ```python
  import micropip
  await micropip.install("cowsay")
  import cowsay
  ```

- `input()`, plots and access to the web page are not supported.

## Highlighted Lines

Add `hl_lines` to a code block to highlight some of its lines. Give line numbers and ranges, counted from 1:

````markdown
```python title="app.py" hl_lines="1 3-4"
from clientele import api
client = api.APIClient(base_url="https://api.example.com")
@client.get("/users/{id}")
def get_user(result: dict, id: int) -> dict: ...
```
````

It works with `title`, `linenos` and `run`. A value that isn't numbers and ranges highlights nothing.

## CV Pages

A markdown file with `layout: cv` is a CV. `pb build` writes it as a web page in the site chrome, styled as a white A4 sheet with a **Download PDF** link, and as a one-page A4 PDF next to it: `/cv/index.html` and `/cv/Paul-Hallett-CV.pdf` for the example below.

```markdown
---
publish: true
slug: cv
layout: cv
title: Paul Hallett
tagline: Engineering leader who builds and runs high-trust production platforms.
location: Norwich, UK
email: case@hey.com
phone: "+44 7745 804293"
github: github.com/phalt
sidebar: [Education, Skills, Technologies, Awards, Languages, Values, Hobbies]
---

I lead the team behind Kraken Phone, a real-time telephony and voice AI platform.

## Experience

### Kraken Tech — *Lead Software Engineer, Kraken Phone*
London UK · Energy retail operating platform · Jan 2024 – Present

- **Promoted** to Lead in Oct 2025.

## Technologies

`Python` `Django` `FastAPI`
```

The full example is [`tests/fixtures/cv/cv.md`](tests/fixtures/cv/cv.md).

| Field | Description |
| --- | --- |
| `layout` | `cv`. Required. |
| `publish`, `slug` | The usual rules: `pb build` skips a CV without `publish: true`. Leave it off bespoke CVs and render them with [`pb pdf`](#pb-pdf). |
| `title` | Your name, shown in the header. |
| `tagline` | One line under your name. Also the page's description. |
| `location`, `email`, `github`, `website` | Contact lines, top right. Empty fields are left out. `github` and `website` link to `https://` + the value. |
| `phone` | **PDF only.** It is never written into HTML. Delete it to drop it everywhere. |
| `sidebar` | Names of the sections that go in the right-hand column. |
| `pdf_name` | The PDF filename. Default: the title with dashes for spaces, plus `-CV.pdf`. |

- Text before the first `##` is the intro.
- Each `##` starts a section. Sections named in `sidebar` (case-insensitive) go in the right-hand column, the rest in the main column, both in source order. A `sidebar` name that matches no section is a build warning.
- `### Company — *Role*` followed by a one-line paragraph is a role heading with a meta line under it.
- Inline code in the sidebar (`` `Python` ``) shows as square amber tags.
- The body is rendered like an article, so wikilinks, callouts and footnotes work. `pb pdf` has no site to link to, so its wikilinks are plain text.
- CVs are in `sitemap.xml`, but not in the RSS feed, article listings, tags or prev/next links.
- With `--incremental`, a CV's page and PDF are only regenerated when its source file changes. Unpublishing or deleting a CV removes its PDF too.

The layout and fonts are `templates/cv.html` (the PDF), `templates/cv_page.html` (the web page), the shared `templates/_cv.html`, and `templates/static/cv.css` with Inter and JetBrains Mono in `templates/static/fonts/` (SIL Open Font License). A custom `--templates` directory without these files uses the bundled ones.

## llms.txt

[llms.txt](https://llmstxt.org) is a Markdown file that tells AI tools what your site is about and which pages matter. If there is a published `llms.md` file (case-insensitive) in the root of your source directory, `pb build` turns it into `/llms.txt`. If there is no such file, no `llms.txt` is written.

```markdown
---
publish: true
---

# My Blog

> Articles about Python and API design.

## Start here

- [[My First Post]]: why I started this blog
- [[about|About me]]

## Articles

{{ articles }}
```

- `publish: true` is required. A slug is not.
- The frontmatter is removed and the body stays Markdown. It is not converted to HTML.
- Wikilinks become Markdown links with absolute URLs. A wikilink to a page that is not published becomes plain text, with a build warning. Wikilinks in code are left alone.
- `{{ articles }}`, on a line of its own, becomes a list of every published page in `articles/`, newest first: `- [title](url): description`. Pages without a `description` use the start of their text. The placeholder is optional.
- `llms.md` is not a page: it is not in the sitemap, RSS feed or listings.
- `llms.txt` is written on every build, including `--incremental` builds. An `--incremental` build also deletes it if you delete or unpublish `llms.md`.

## Public Files

Files in a `public/` folder in the root of your source directory are copied unchanged to the root of the site. Use it for files that must have an exact name and path:

| Source file | URL |
| --- | --- |
| `public/robots.txt` | `/robots.txt` |
| `public/.well-known/security.txt` | `/.well-known/security.txt` |
| `public/google1234.html` | `/google1234.html` |

- Everything in `public/` is published. There is no `publish` check, and Markdown files are copied, not rendered.
- Files in `public/` replace generated files with the same path. The build shows a warning when this happens.
- A `public/robots.txt` replaces the generated one, so include your own `Sitemap: https://example.com/sitemap.xml` line.
- Hidden files (names that start with a dot) are skipped, except `.well-known` and `.nojekyll`.
- If you delete a file from `public/`, the next build removes it from the output.
- The files are not in the sitemap, RSS feed or listings.
- `public/` is ignored if it is your `slides_directory` or if you build the site into it.

Obsidian hides folders that start with a dot and does not edit `.txt` files by default, so use another editor for these files.

If you change `deploy.yml`, note that `actions/upload-pages-artifact` v4 leaves out hidden files such as `.well-known`, and v5 needs `include-hidden-files: true`. The included workflow uses v3, which keeps them.

## Incremental Builds

For large vaults, re-rendering every article on each build can be slow. Pass `--incremental` to skip articles whose source file has not been modified since the last build:

```sh
uv run pb build --source ~/obsidian/blog --output ./_site --incremental
```

How it works:

- At the end of every build (full or incremental) a manifest file `.pb-manifest.json` is written to the output directory. It records each article's source path and its modification time.
- On the next `--incremental` build, articles whose source `mtime` matches the manifest are skipped — their existing HTML files are left untouched.
- Articles that have been modified (or are new) are fully re-rendered.
- Source files that have been **deleted** since the last build have their output HTML removed automatically.
- Shared pages (all-articles listing, tag pages, RSS feed, `sitemap.xml`, `robots.txt`, `404.html`) and [`llms.txt`](#llmstxt) are always regenerated — they reflect the full article set.

`--incremental` is compatible with `--drafts`. Draft articles are tracked in the manifest when `--drafts` is active.

## Development

```sh
make install    # uv sync — install all dependencies
make test       # uv run pytest
make lint       # uv run ruff check .
make format     # uv run ruff format .
make clean      # remove _site/, __pycache__, and egg-info
```

## Fork Your Own Copy

Paulblish is designed so anyone can fork it and run their own blog. To set up your own:

1. Fork this repository (or use "Use this template" on GitHub).
2. Clone it locally and run `make install`.
3. Configure your site — pick whichever suits your workflow:

   **Option A — `site.toml`** (create in the root of your Obsidian directory):

   ```toml
   [site]
   title = "My Blog"
   base_url = "https://yourusername.github.io/yourrepo"
   description = "A blog about things."
   author = "Your Name"
   cname = ""   # set to your custom domain, or leave empty
   avatar = ""  # path to a square image, or leave empty
   ```

   **Option B — `Home.md` frontmatter** (add fields to your existing `Home.md`):

   ```yaml
   ---
   publish: true
   title: "My Blog"
   base_url: "https://yourusername.github.io/yourrepo"
   description: "A blog about things."
   author: "Your Name"
   ---
   ```

4. Ensure your markdown files have `publish: true` in their frontmatter.
5. Create a `Home.md` in the root of your content directory for your index page.
6. Build the site:

   ```sh
   uv run pb build --source /path/to/your/obsidian/dir --output ./_site
   ```

7. Commit the `_site/` directory and push to `main`.
8. In your GitHub repo settings, enable Pages and set it to deploy from GitHub Actions.

The `pb` tool, templates, and styles are all included in the repo. Customise the templates in `templates/` and the CSS in `templates/static/style.css` to make it your own.
