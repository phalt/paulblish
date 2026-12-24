"""llms.txt support: an ``llms.md`` note at the vault root is published as ``/llms.txt``.

The llms.txt format (https://llmstxt.org) is Markdown, so the note is not rendered to HTML. Only the
Obsidian syntax is converted: wikilinks become absolute Markdown links and ``{{ articles }}`` becomes
a list of the published articles.
"""

import re
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from urllib.parse import quote

import frontmatter

from paulblish.feed import _item_description
from paulblish.linker import _normalise
from paulblish.models import Article, SiteConfig
from paulblish.scanner import SkippedFile, _is_llms

LLMS_OUTPUT = "llms.txt"

# Fenced blocks and inline code match first, so wikilinks inside them are left alone.
# ![[embeds]] are not links and are left alone too.
_CODE_OR_WIKILINK_RE = re.compile(
    r"(?P<code>^[ \t]*(?P<fence>`{3,}|~{3,}).*?^[ \t]*(?P=fence)|`[^`\n]+`)"
    r"|(?<!!)\[\[(?P<target>[^\]|]+?)(?:\|(?P<alias>[^\]]+?))?\]\]",
    re.M | re.S,
)
_ARTICLES_RE = re.compile(r"^[ \t]*\{\{[ \t]*articles[ \t]*\}\}[ \t]*$", re.M)


@dataclass
class LlmsFile:
    source_path: Path
    relative_path: Path
    body_markdown: str


def scan_llms(source_dir: Path, include_drafts: bool = False) -> tuple[LlmsFile | None, list[SkippedFile]]:
    """Load the vault's llms.md. Needs ``publish: true`` like any note, but no slug.

    The filename is case-insensitive, so a case-sensitive filesystem can hold several: the first published one wins.
    """
    llms: LlmsFile | None = None
    skipped: list[SkippedFile] = []
    for path in sorted(p for p in source_dir.glob("*.md") if _is_llms(p, source_dir)):
        relative_path = path.relative_to(source_dir)
        try:
            post = frontmatter.load(path)
        except Exception as e:
            skipped.append(SkippedFile(path=relative_path, reason=f"failed to parse frontmatter: {e}"))
            continue
        if not include_drafts and str(post.metadata.get("publish", False)).lower() != "true":
            skipped.append(SkippedFile(path=relative_path, reason="publish is not true"))
        elif llms is not None:
            skipped.append(SkippedFile(path=relative_path, reason=f"{llms.relative_path} is already llms.txt"))
        else:
            llms = LlmsFile(source_path=path, relative_path=relative_path, body_markdown=post.content)
    return llms, skipped


def _link(text: str, url_path: str, site: SiteConfig) -> str:
    label = re.sub(r"([\[\]])", r"\\\1", text)
    return f"[{label}]({site.base_url}{quote(url_path, safe='/%')})"


def _article_list(articles: list[Article], site: SiteConfig) -> str:
    """One ``- [title](url): description`` line per page in articles/, newest first (as in the RSS feed)."""
    listed = [a for a in articles if not a.is_home and (a.path_prefix + "/").startswith("articles/")]
    lines = []
    for article in sorted(listed, key=lambda a: a.date, reverse=True):
        description = " ".join(unescape(_item_description(article)).split())
        line = f"- {_link(article.title, article.url_path, site)}"
        lines.append(f"{line}: {description}" if description else line)
    return "\n".join(lines)


def generate_llms(
    llms: LlmsFile, articles: list[Article], site: SiteConfig, path_map: dict[str, str]
) -> tuple[str, list[str]]:
    """Return the llms.txt text and a warning for each wikilink with no published page.

    Run after the articles are rendered: articles without a description are listed with an excerpt.
    """
    warnings: list[str] = []

    def _convert(match: re.Match) -> str:
        if match["code"]:
            return match["code"]
        target = match["target"].strip()
        text = (match["alias"] or target).strip()
        url_path = path_map.get(_normalise(target))
        if url_path is None:
            warnings.append(f"{llms.relative_path}: no published page for [[{target}]]")
            return text
        return _link(text, url_path, site)

    text = _CODE_OR_WIKILINK_RE.sub(_convert, llms.body_markdown)
    # Last, so nothing in an article's title or description is converted
    text = _ARTICLES_RE.sub(lambda _: _article_list(articles, site), text)
    return text.strip() + "\n", warnings


def write_llms(output_dir: Path, text: str) -> Path:
    path = output_dir / LLMS_OUTPUT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
