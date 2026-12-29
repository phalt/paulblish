"""markdown-it-py plugin that gives h1-h3 headings an id and lists them for the table of contents."""

import re

from markdown_it import MarkdownIt
from markdown_it.rules_core import StateCore
from markdown_it.token import Token

from paulblish.models import Heading

_ID_ATTR_RE = re.compile(r"""\bid\s*=\s*["']?([^"'\s>]+)""", re.IGNORECASE)
# Ids that the templates use. A heading comes earlier in the page, so it would win getElementById().
_TEMPLATE_IDS = frozenset({"nav-toggle", "python-worker", "toc-title"})


def toc_plugin(md: MarkdownIt) -> None:
    """Register the heading rule. It only runs when env has a "toc" list, so CVs are unchanged."""
    md.core.ruler.push("toc", _toc_rule)


def _heading_text(inline: Token) -> str:
    """The heading as plain text: no markup, images or footnote markers."""
    parts = []
    for child in inline.children or []:
        if child.type in ("text", "code_inline"):
            parts.append(child.content)
        elif child.type == "wikilink":
            parts.append(child.meta["alias"] or child.meta["target"])
        elif child.type in ("softbreak", "hardbreak"):
            parts.append(" ")
    return " ".join("".join(parts).split())


def _slugify(text: str) -> str:
    return re.sub(r"[\s-]+", "-", re.sub(r"[^\w\s-]", "", text.lower())).strip("-") or "section"


def _toc_rule(state: StateCore) -> None:
    toc: list[Heading] | None = state.env.get("toc")
    if toc is None:
        return
    # Ids in the author's own HTML stay theirs: an embedded tool may look them up from its script
    used = {*_TEMPLATE_IDS, *_ID_ATTR_RE.findall(state.src)}
    for token, inline in zip(state.tokens, state.tokens[1:], strict=False):
        if token.type != "heading_open" or token.tag not in ("h1", "h2", "h3"):
            continue
        text = _heading_text(inline)
        if not text:
            continue
        slug = heading_id = _slugify(text)
        n = 1
        while heading_id in used:
            heading_id = f"{slug}-{n}"
            n += 1
        used.add(heading_id)
        token.attrSet("id", heading_id)
        toc.append(Heading(level=int(token.tag[1]), text=text, id=heading_id))
