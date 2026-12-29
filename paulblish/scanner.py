import math
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import frontmatter

from paulblish.models import Article


@dataclass
class SkippedFile:
    path: Path
    reason: str


def _resolve_slug(metadata: dict) -> str | None:
    """Return slug from frontmatter, using permalink as alias. Returns None if neither exists.

    Leading and trailing slashes are stripped and the result is lowercased so that
    output paths are consistent across case-sensitive (Linux) and case-insensitive
    (macOS) filesystems.
    """
    slug = metadata.get("slug")
    if slug:
        return str(slug).strip("/").lower()
    permalink = metadata.get("permalink")
    if permalink:
        return str(permalink).strip("/").lower()
    return None


def _resolve_title(metadata: dict, filename: str) -> str:
    """Resolve title: frontmatter -> filename without extension."""
    title = metadata.get("title")
    if title:
        return str(title)
    return Path(filename).stem


def _resolve_date(metadata: dict, file_path: Path) -> datetime:
    """Resolve date: frontmatter created -> date -> file mtime."""
    date = metadata.get("created") or metadata.get("date")
    if date is not None:
        if isinstance(date, datetime):
            return date
        # python-frontmatter parses YAML dates as datetime.date
        return datetime(date.year, date.month, date.day)
    mtime = file_path.stat().st_mtime
    return datetime.fromtimestamp(mtime)


def _resolve_layout(metadata: dict) -> str:
    return str(metadata.get("layout") or "").strip().lower()


def _resolve_image(metadata: dict) -> str:
    """The share image: a path, a URL or an Obsidian link. Unquoted, YAML reads [[pic.png]] as nested lists."""
    image = metadata.get("image")
    while isinstance(image, list):
        image = image[0] if image else None
    text = str(image or "").strip()
    if match := re.fullmatch(r"!?\[\[(.+?)\]\]", text):
        text = match.group(1).split("|")[0].strip()
    return text


def _is_home(file_path: Path, source_dir: Path) -> bool:
    """Check if file is Home.md (case-insensitive) at source root."""
    return file_path.parent == source_dir and file_path.stem.lower() == "home"


def _is_llms(file_path: Path, source_dir: Path) -> bool:
    """Check if file is llms.md (case-insensitive) at source root: it becomes llms.txt, not a page."""
    return file_path.parent == source_dir and file_path.stem.lower() == "llms"


def scan(
    source_dir: Path,
    include_drafts: bool = False,
    exclude_dir: Path | None = None,
    public_dir: Path | None = None,
) -> tuple[list[Article], list[SkippedFile]]:
    """Scan source directory for publishable markdown files.

    Returns (articles, skipped) where articles are valid Article instances
    and skipped contains files that were found but not included, with reasons.
    Files under *exclude_dir* (the slides directory) are left to the deck scanner,
    a root llms.md to ``llms.scan_llms``, and files under *public_dir* to ``public.scan_public``.
    """
    articles: list[Article] = []
    skipped: list[SkippedFile] = []

    md_files = sorted(source_dir.rglob("*.md"))

    for file_path in md_files:
        if exclude_dir is not None and file_path.is_relative_to(exclude_dir):
            continue
        if public_dir is not None and file_path.is_relative_to(public_dir):
            continue
        if _is_llms(file_path, source_dir):
            continue
        relative_path = file_path.relative_to(source_dir)

        # Parse frontmatter
        try:
            post = frontmatter.load(file_path)
        except Exception as e:
            skipped.append(SkippedFile(path=relative_path, reason=f"failed to parse frontmatter: {e}"))
            continue

        metadata = post.metadata

        # Check publish flag — compare by value to handle both bool True and string "true"
        publish = metadata.get("publish", False)
        if not include_drafts and str(publish).lower() != "true":
            skipped.append(SkippedFile(path=relative_path, reason="publish is not true"))
            continue

        # Resolve slug (required)
        slug = _resolve_slug(metadata)
        if slug is None:
            skipped.append(SkippedFile(path=relative_path, reason="missing slug (no slug or permalink in frontmatter)"))
            continue

        # Build path components
        is_home = _is_home(file_path, source_dir)
        _parent = str(relative_path.parent)
        path_prefix = _parent.lower() if _parent != "." else ""

        if is_home:
            url_path = "/"
        elif path_prefix:
            url_path = f"/{path_prefix}/{slug}/"
        else:
            url_path = f"/{slug}/"

        word_count = len(post.content.split())
        reading_time = max(1, math.ceil(word_count / 200))

        article = Article(
            source_path=file_path,
            relative_path=relative_path,
            path_prefix=path_prefix,
            title=_resolve_title(metadata, file_path.name),
            slug=slug,
            url_path=url_path,
            date=_resolve_date(metadata, file_path),
            body_markdown=post.content,
            tags=metadata.get("tags") or [],
            description=str(metadata.get("description", "")),
            image=_resolve_image(metadata),
            is_home=is_home,
            layout=_resolve_layout(metadata),
            comments=metadata.get("comments") is not False,
            reading_time_minutes=reading_time,
        )
        articles.append(article)

    return articles, skipped
