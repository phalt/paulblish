# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.5.0] - Unreleased

### Added

- Bitmap site icons. The build draws `/favicon.ico` and `/apple-touch-icon.png` from `emoji_favicon` with the included Noto Color Emoji font, so the site has icon files for Bluesky profile links and the iOS Home Screen. After the upgrade, run a full build (without `--incremental`), so that every page links to them.
- Social cards. Every article gets its own share image (`og:image`) with its title, a summary, tags and date, so shared links no longer show the `avatar`. The design is an SVG template, `templates/social_card.svg`, saved as a PNG because social sites do not accept SVG. Set `image` in the frontmatter to use your own image, SVG included. All other pages share one site card, or the `image` of `Home.md`. Adds the dependency `resvg-py`, which needs no system libraries.
- Comments on highlighted text. Set `comments` to your AT Protocol DID, and readers can select text in an article, sign in with Bluesky or another AT Protocol account, and start a thread. Comments are records in the readers' own accounts (`software.paulwrites.annotation`, see `lexicons/`), so there is no server. Threads show in the right margin, or behind a numbered dot on narrow screens. The site owner can hide comments.
- Top-level `.js` files in `templates/static/` get a content hash in their name, like stylesheets.
- Table of contents. Articles with two or more h1, h2 or h3 headings list them in the left margin on windows 1200px or wider, with the current section marked. Headings now have an `id`, so you can link to a section (`/articles/post/#section`).
- Highlighted lines. ` ```python hl_lines="1 3-4" ` highlights lines 1, 3 and 4 of a code block. It works with `title`, `linenos` and `run`.
- Runnable Python. A ` ```python run ` block gets a Run button that executes it in the reader's browser with [Pyodide](https://pyodide.org) (Python 3.14). Pyodide loads on the first click, only on pages that use it.
- `llms.txt` support. A published `llms.md` in the root of the source directory becomes [`/llms.txt`](https://llmstxt.org). It stays Markdown: the frontmatter is removed, wikilinks become absolute links, and an optional `{{ articles }}` line becomes a list of your published articles with their descriptions.
- `public/` folder. Files in `public/` in the root of the source directory are copied unchanged to the site root, for example `public/robots.txt` or `public/.well-known/security.txt`. They replace generated files with the same path, with a warning. Hidden files other than `.well-known` and `.nojekyll` are skipped. If your vault already has a `public/` folder of notes, rename it: its Markdown files are now copied, not rendered.
- CV pages. A markdown file with `layout: cv` becomes `/<slug>/index.html`, a white A4 sheet in the site chrome, plus a one-page A4 PDF next to it, rendered with [WeasyPrint](https://weasyprint.org). Sections named in the `sidebar` frontmatter go in the right-hand column. `phone` is only ever in the PDF. CVs are in the sitemap but not the feed or listings, and `--incremental` only regenerates a PDF when its source changes.
- `pb pdf FILE` renders one CV to PDF, ignoring `publish`, for bespoke CVs that are never published. It needs no `site.toml` and writes nothing to `_site/`.
- Inter and JetBrains Mono are vendored in `templates/static/fonts/` (from Fontsource, SIL Open Font License). The CV and the site theme (`style.css`) both load them, so the site no longer falls back to system fonts when they aren't installed.
- `weasyprint` is a core dependency. It needs pango: `brew install pango` on macOS, `libpango-1.0-0 libpangoft2-1.0-0` on Debian or Ubuntu.

### Changed

- New theme, Night Flight: a painted 1980s anime sky with a slowly turning planet, a ship with a flickering engine, a space station in the footer, race-team lettering and cut-corner panels. It covers articles, listings, tools, comments, callouts and social cards. The pictures don't move for readers who ask for reduced motion. The names of the colour variables have not changed, so tools in your articles take the new colours. After the upgrade, run a full build (without `--incremental`).
- The home page shows the site title in large lettering. It replaces the block-character banner, which was fixed in the template.
- New vendored fonts: Dela Gothic One, Zen Dots and Saira (from Fontsource, SIL Open Font License). Inter and JetBrains Mono stay for the CV and for code.

## [Unreleased]

### Added

- Slide decks in the Obsidian [Advanced Slides](https://github.com/MSzturc/obsidian-advanced-slides) format. Every `publish: true` file in `slides/` becomes a reveal.js presentation at `/slides/<slug>/`, listed on a `/slides/` index page and in the sitemap (not the feed or article listings). The plugin's markdown processing is ported to Python and checked against all of its own test snapshots, and the same runtime loads from jsDelivr at the plugin's pinned versions (reveal.js 4.3.1, notes, highlight, maths, charts) with integrity hashes. Only the plugin's own themes and layout CSS are vendored in `templates/reveal/`, so decks look the same as in Obsidian. The chalkboard, menu, pointer and timer plugins are not included. Mermaid diagrams use Pele, wikilinks link to published pages, and images follow the article asset rules. Set `slides_directory` and `slides_css` (site-wide deck stylesheets) in `Home.md` frontmatter.

- `kofi` site config field. Set it to your Ko-fi page ID to add a coffee icon to the social links (nav and footer) and a "Support me on Ko-fi" button to the footer of every page. Plain links, no Ko-fi widget script.
- Tool widgets for ` ```html embed ` blocks: styled form controls, sliders, meters and progress bars with no classes, plus one-class widgets (`row`, `fields`, `panel`, `switch`, `segmented`, `knob`, `gauge`, `bars`, `stats`, `error`, `live`). Pages with an embed load a small helper script that fills slider tracks, updates `output.live` readouts and makes `knob` dials draggable. See `tests/fixtures/tool_widgets.md` for every widget and the HTML to write. Embeds and widgets work in any markdown file, including `Home.md`.

### Changed

- Theme palette tidied and nudged towards [rundot.dev](https://rundot.dev): cooler neutral greys, slightly brighter teal and amber. Every colour in `style.css` now comes from a `:root` variable.
- Embedded tools now match the rest of the site: framed like code blocks (1px border, same header strip), teal controls instead of amber, no offset drop shadows or punched holes. The graph paper stays. Amber is kept for tool results, as with tags.
- Callouts and plain code blocks use the same frame as highlighted code blocks and tools (1px border, rounded corners, header strip). The callout type now colours only its title.
- The article date and reading time sit on one line.
- `pb build`, `pb clean` and `pb serve` output is coloured with [Rich](https://github.com/Textualize/rich): green ✓, red ✗, yellow warnings, red errors. Piped output and `NO_COLOR` stay plain text.

### Fixed

- Danger and caution callouts had no colour (`--accent-pink` was never defined).
- Dead wikilinks and numbers in code blocks were too dark to read; they now use `--accent-pink`.
- `---` rules and the footnote separator were unstyled (bright browser default); they are now a 1px border line.
- Code blocks with line numbers no longer draw a table border around the code.
- RSS excerpts no longer include JavaScript or CSS source from embedded tools.
- Wikilinks resolve by filename as well as frontmatter `title`, so `[[Tools Widgets]]` finds a note titled "Tool widgets". Links between articles and tools now work in both directions.
- Line charts in slide decks drew only their points. Each series now gets a border in its fill colour, set in the deck template so the chart markup stays identical to Advanced Slides. A deck theme can also set series colours with `--chart-color-1`, `--chart-color-2` and so on.

- Mermaid diagrams are rendered with [Pele](https://pele.run) instead of mermaid.js. Pele is roughly a seventh of the download, lays diagrams out to fit narrow screens, adds zoom for large diagrams, and is themed from the site palette via CSS variables. The version is pinned in `paulblish/templating.py` (`PELE_VERSION`).

## [0.1.0] - Unreleased

### Added

- `pb build` command — converts a markdown directory into a static HTML site.
  - Recursive directory walk with frontmatter parsing (`python-frontmatter`).
  - `publish: true` gating; files without it are skipped and reported.
  - Directory-preserving URL paths (e.g. `articles/foo.md` → `/articles/foo/`).
  - `Home.md` (case-insensitive) maps to the site index (`/`).
  - Wikilink resolution (`[[note]]` and `[[note|alias]]`) with dead-link handling.
  - Obsidian embed syntax (`![[image.png]]`) rewritten to `<img>` tags.
  - Callout blocks, `==highlight==` marks, footnotes, and Mermaid diagrams.
  - Jinja2 templating with cyberpunk / brutalist aesthetic (muted CP2077 palette).
  - Home page with ASCII art banner and optional avatar image.
  - All-pages listing grouped by directory prefix (`/all/`).
  - Tag index pages (`/tags/{tag}/index.html`) for each unique tag.
  - Asset discovery, collision-safe copying, and HTML path rewriting.
  - `CNAME` file generation when `site.cname` is configured.
  - `--drafts` flag to include unpublished articles in the build.
  - `--base-url` and `--templates` CLI overrides.
  - Build stats and elapsed time in final output line.
- `pb clean` command — removes the output directory.
- `pb serve` command — serves the built site locally for preview.
- `site.toml` configuration with `title`, `base_url`, `description`, `author`, `cname`, `avatar`.
- GitHub Actions workflows: `deploy.yml` (push-to-Pages) and `test.yml` (lint + test on PRs).
- Default cyberpunk templates and `style.css`.
- `--incremental` flag for `pb build` — skips re-rendering articles unchanged since the last build; deleted source files have their output HTML removed automatically; a `.pb-manifest.json` manifest is written to the output directory on every build.
