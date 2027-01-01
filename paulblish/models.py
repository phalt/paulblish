from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class Heading:
    """An h1, h2 or h3 in an article body, for the table of contents."""

    level: int
    text: str
    id: str


@dataclass
class Article:
    source_path: Path
    relative_path: Path
    path_prefix: str
    title: str
    slug: str
    url_path: str
    date: datetime
    body_markdown: str
    tags: list[str] = field(default_factory=list)
    description: str = ""
    image: str = ""  # frontmatter: a file in the vault or a URL, shown when the article is shared
    social_image: str = ""  # set by the build: absolute URL of the share image
    body_html: str = ""
    toc: list[Heading] = field(default_factory=list)
    is_home: bool = False
    layout: str = ""
    comments: bool = True
    reading_time_minutes: int = 0
    assets: list[Path] = field(default_factory=list)
    prev_article: Article | None = field(default=None)
    next_article: Article | None = field(default=None)


@dataclass
class SiteConfig:
    title: str
    base_url: str
    description: str
    author: str
    cname: str = ""
    avatar: str = ""
    github: str = ""
    bluesky: str = ""
    email: str = ""
    kofi: str = ""
    emoji_favicon: str = ""
    # DID of the site owner. Set: articles have comments on highlighted text, and this account can hide them
    comments: str = ""
    # Slide decks (Advanced Slides format): source folder, and site-wide stylesheets for every deck
    slides_directory: str = "slides"
    slides_css: list[str] = field(default_factory=list)
    # Set by the build when at least one deck is published: URL path of the slides index
    slides_url: str = ""
    # Set by the build: absolute URL of the share image of every page that has none of its own
    social_image: str = ""
    # Set by the build when /favicon.ico and /apple-touch-icon.png are drawn from emoji_favicon: their version
    bitmap_favicon: str = ""


@dataclass
class Deck:
    """A slide deck: one markdown file in the slides directory, rendered with reveal.js."""

    source_path: Path
    relative_path: Path
    title: str
    slug: str
    url_path: str
    date: datetime
    text: str
    description: str = ""
    html: str = ""


@dataclass
class CV:
    """A CV: a markdown file with ``layout: cv``, written as a web page and a one-page A4 PDF."""

    source_path: Path
    relative_path: Path
    title: str
    slug: str
    url_path: str
    date: datetime
    body_markdown: str
    tagline: str = ""
    location: str = ""
    email: str = ""
    phone: str = ""  # PDF only: the web page is rendered from a copy without it
    github: str = ""
    website: str = ""
    pdf_name: str = ""
    sidebar: list[str] = field(default_factory=list)
    intro_html: str = ""
    main_html: str = ""
    side_html: str = ""
