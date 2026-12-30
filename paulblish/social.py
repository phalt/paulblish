"""Social cards: the image that Bluesky, Mastodon and others show when a page is shared (``og:image``).

Every article gets a card drawn from ``templates/social_card.svg``: its title, a summary, tags and date.
No social site accepts an SVG as a share image, so the card is saved as a PNG, ``social.png``, next to the
page. ``image`` in the frontmatter replaces the card. All other pages share one site card, ``/social.png``.
"""

from __future__ import annotations

import html
import re
from functools import cache
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urlsplit

import resvg_py
from fontTools.ttLib import TTFont

from paulblish.assets import AssetRef, _find_file, _is_image
from paulblish.models import Article, SiteConfig
from paulblish.templating import DEFAULT_TEMPLATES, _create_env

CARD_NAME = "social.png"
TEMPLATE = "social_card.svg"
WIDTH, HEIGHT = 1200, 630
MARGIN = 80
TEXT_WIDTH = WIDTH - 2 * MARGIN

# Title sizes, largest first: the first one that fits the title on MAX_TITLE_LINES lines is used
TITLE_SIZES = (80, 66, 54)
MAX_TITLE_LINES = 3
TITLE_LEADING = 1.12
SUMMARY_SIZE = 31
SUMMARY_LEADING = 42
MAX_SUMMARY_LINES = 3
SUMMARY_LENGTH = 200  # characters: about what MAX_SUMMARY_LINES hold
CONTENT_BOTTOM = 508  # the last line of the summary; the title and the summary are placed upwards from here
TAGS_WIDTH = 340  # the date and the domain are to the right of them
META_SIZE = 24

TITLE_FONT = "dela-gothic-one-latin-400-normal"
META_FONT = "zen-dots-latin-400-normal"
BODY_FONT = "saira-latin-400-normal"
# Latin fonts first: the ext files share their family names and only fill in what these lack
FONTS = (
    TITLE_FONT,
    META_FONT,
    BODY_FONT,
    "dela-gothic-one-latin-ext-400-normal",
    "zen-dots-latin-ext-400-normal",
    "saira-latin-ext-400-normal",
)


@cache
def _font(name: str) -> tuple[bytes, dict[int, float]]:
    """A vendored font as TrueType (resvg can't read WOFF2), and the width of each character in ems."""
    font = TTFont(DEFAULT_TEMPLATES / "static" / "fonts" / f"{name}.woff2")
    units, metrics = font["head"].unitsPerEm, font["hmtx"]
    widths = {code: metrics[glyph][0] / units for code, glyph in font.getBestCmap().items()}
    font.flavor = None
    buffer = BytesIO()
    font.save(buffer)
    return buffer.getvalue(), widths


def _text_width(text: str, font: str, size: float) -> float:
    widths = _font(font)[1]
    return sum(widths.get(ord(char), 1.0) for char in text) * size


def wrap(text: str, font: str, size: float, max_lines: int, width: float = TEXT_WIDTH) -> list[str]:
    """Break *text* into lines that fit *width*. What doesn't fit on *max_lines* is cut with an ellipsis."""
    lines: list[str] = []
    line = ""
    for word in text.split():
        candidate = f"{line} {word}" if line else word
        if _text_width(candidate, font, size) <= width:
            line = candidate
            continue
        if line:
            lines.append(line)
        # A word wider than the card (a URL, or text in a script without spaces) breaks anywhere
        while _text_width(word, font, size) > width:
            end = len(word) - 1
            while end > 1 and _text_width(word[:end], font, size) > width:
                end -= 1
            lines.append(word[:end])
            word = word[end:]
        line = word
    if line:
        lines.append(line)
    if len(lines) <= max_lines:
        return lines

    last = lines[max_lines - 1]
    while last and _text_width(f"{last}…", font, size) > width:
        last = last.rsplit(" ", 1)[0] if " " in last else last[:-1]
    return [*lines[: max_lines - 1], f"{last.rstrip(' ,.;:-–—')}…"]


def summary(article: Article) -> str:
    """The description, or else the opening paragraphs, enough of them to fill the card."""
    if article.description:
        return html.unescape(article.description)
    body = re.sub(r"<(script|style|pre)\b[^>]*>.*?</\1>", " ", article.body_html, flags=re.S | re.I)
    text = ""
    for paragraph in re.findall(r"<p\b[^>]*>(.*?)</p>", body, flags=re.S | re.I):
        text = f"{text} {html.unescape(re.sub(r'<[^>]+>', '', paragraph))}"
        if len(text) > SUMMARY_LENGTH:
            break
    return " ".join(text.split())


def card_svg(
    title: str,
    text: str,
    kicker: str,
    site: SiteConfig,
    tags: list[str] | None = None,
    date: str = "",
    templates_dir: Path | None = None,
) -> str:
    """Lay out one card. SVG has no line wrapping, so the template gets lines with their positions."""
    for size in TITLE_SIZES:
        title_lines = wrap(title, TITLE_FONT, size, MAX_TITLE_LINES)
        if len(wrap(title, TITLE_FONT, size, MAX_TITLE_LINES + 1)) <= MAX_TITLE_LINES:
            break

    # A long title leaves less room for the summary, so that the ship at the top stays clear
    summary_lines = wrap(text, BODY_FONT, SUMMARY_SIZE, MAX_SUMMARY_LINES + 1 - max(1, len(title_lines)))
    summary_top = CONTENT_BOTTOM - (len(summary_lines) - 1) * SUMMARY_LEADING
    title_bottom = summary_top - 62 if summary_lines else CONTENT_BOTTOM
    placed_title = [
        {"text": line, "y": round(title_bottom - (len(title_lines) - 1 - i) * size * TITLE_LEADING)}
        for i, line in enumerate(title_lines)
    ]

    # Whole tags only, as many as fit
    shown = ""
    for tag in tags or []:
        candidate = f"{shown} #{tag}".strip()
        if _text_width(candidate, META_FONT, META_SIZE) > TAGS_WIDTH:
            break
        shown = candidate

    env = _create_env([templates_dir, DEFAULT_TEMPLATES] if templates_dir else None)
    return env.get_template(TEMPLATE).render(
        site=site,
        kicker=wrap(kicker, META_FONT, META_SIZE, 1),
        title_lines=placed_title,
        title_size=size,
        summary_lines=[{"text": line, "y": summary_top + i * SUMMARY_LEADING} for i, line in enumerate(summary_lines)],
        summary_size=SUMMARY_SIZE,
        meta_size=META_SIZE,
        tags=shown,
        date=date,
        domain=wrap(site.cname or urlsplit(site.base_url).netloc, META_FONT, META_SIZE, 1, width=400),
    )


def render_card(svg: str) -> bytes:
    """Draw a card as PNG with the vendored fonts, so that every machine produces the same file."""
    known = set().union(*(_font(name)[1] for name in FONTS))
    # Emoji, Japanese and so on are not in the vendored fonts: only then use the ones on this machine
    needs_system_fonts = any(ord(char) not in known and not char.isspace() for char in svg)
    return _png(
        svg_string=svg,
        font_data=[_font(name)[0] for name in FONTS],
        skip_system_fonts=not needs_system_fonts,
        resources_dir=str(DEFAULT_TEMPLATES),  # for social_card.webp, the picture behind the text
    )


def _png(**options) -> bytes:
    return bytes(resvg_py.svg_to_bytes(width=WIDTH, **options))


def _is_url(ref: str) -> bool:
    return ref.startswith(("http://", "https://"))


def _is_svg(ref: str) -> bool:
    return not _is_url(ref) and ref.lower().endswith(".svg")


def _card_dir(article: Article, output_dir: Path) -> Path:
    return output_dir / article.url_path.strip("/")


def _custom_image(
    article: Article, source_dir: Path, output_dir: Path, site: SiteConfig, asset_refs: list[AssetRef]
) -> str:
    """The URL of the article's own ``image``. Raises ValueError when it can't be used."""
    if _is_url(article.image):
        return article.image
    if not _is_image(article.image):
        raise ValueError(f"image is not an image file: {article.image}")
    if not _is_svg(article.image):
        for ref in asset_refs:
            if ref.original_ref == article.image and ref.source_path:
                return f"{site.base_url}/assets/{quote(ref.output_filename)}"
        raise ValueError(f"image not found: {article.image}")

    source = _find_file(article.image, source_dir)
    if source is None:
        raise ValueError(f"image not found: {article.image}")
    # Always drawn again: the manifest tracks the article's changes, not the SVG's
    png = _png(svg_path=str(source), resources_dir=str(source.parent))
    path = _card_dir(article, output_dir) / CARD_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)
    return f"{site.base_url}{article.url_path}{CARD_NAME}"


def build_social_images(
    articles: list[Article],
    output_dir: Path,
    source_dir: Path,
    site: SiteConfig,
    asset_refs: list[AssetRef],
    templates_dir: Path | None = None,
    changed: list[Article] | None = None,
) -> tuple[list[Path], list[str]]:
    """Set ``social_image`` on every article and on *site*, and write the PNG files they need.

    The home page uses the site card, or its own ``image``, which then is the image of every page that
    isn't an article. With *changed* (incremental builds) other articles keep the card they have.
    Returns (written paths, warnings).
    """
    written: list[Path] = []
    warnings: list[str] = []

    def draw(path: Path, svg: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(render_card(svg))
        written.append(path)

    redraw = None if changed is None else {id(a) for a in changed}
    home = next((a for a in articles if a.is_home), None)
    for article in articles:
        path = _card_dir(article, output_dir) / CARD_NAME
        if article.image:
            try:
                article.social_image = _custom_image(article, source_dir, output_dir, site, asset_refs)
            except ValueError as e:
                warnings.append(f"{article.relative_path}: {e}")
            else:
                if _is_svg(article.image):
                    written.append(path)
                else:
                    path.unlink(missing_ok=True)  # the generated card this image replaces
                continue
        if article.is_home:
            continue
        article.social_image = f"{site.base_url}{article.url_path}{CARD_NAME}"
        if redraw is not None and id(article) not in redraw and path.is_file():
            continue
        draw(
            path,
            card_svg(
                article.title,
                summary(article),
                site.title,
                site,
                tags=article.tags,
                date=article.date.strftime("%d %B %Y"),
                templates_dir=templates_dir,
            ),
        )

    if home and home.social_image:
        site.social_image = home.social_image
    else:
        site.social_image = f"{site.base_url}/{CARD_NAME}"
        draw(
            output_dir / CARD_NAME,
            card_svg(site.title, site.description, site.author, site, templates_dir=templates_dir),
        )
    return written, warnings
