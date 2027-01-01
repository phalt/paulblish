"""Bitmap icons drawn from ``emoji_favicon``: ``/favicon.ico`` and ``/apple-touch-icon.png``.

Browsers can show an SVG icon, but Bluesky, iOS and others need a bitmap file they can download.
"""

from __future__ import annotations

import hashlib
import html
import struct
from functools import cache
from io import BytesIO
from pathlib import Path

import resvg_py
from fontTools.ttLib import TTFont

from paulblish.models import SiteConfig

FONT = Path(__file__).parent / "fonts" / "noto-color-emoji.woff2"
ICO_NAME = "favicon.ico"
APPLE_NAME = "apple-touch-icon.png"
ICO_SIZES = (16, 32, 48)
APPLE_SIZE = 180
TILE = "#110c26"  # --bg in style.css. iOS shows transparent areas as black


# Joiners and variation selectors: part of many emoji, but they draw nothing themselves
INVISIBLE = {0x200D, 0xFE0E, 0xFE0F}


@cache
def _emoji_font() -> tuple[bytes, set[int]]:
    """The vendored emoji font as TrueType (resvg can't read WOFF2), and the characters it has.

    Not the emoji font of the machine: on macOS, resvg picks the system's "Last Resort" font, which draws a
    box with a question mark for every character.
    """
    font = TTFont(FONT)
    characters = set(font.getBestCmap())
    font.flavor = None
    buffer = BytesIO()
    font.save(buffer)
    return buffer.getvalue(), characters


def can_draw(emoji: str) -> bool:
    return {ord(char) for char in emoji} - INVISIBLE <= _emoji_font()[1]


def _draw(emoji: str, size: int, tile: bool = False) -> bytes:
    background = f'<rect width="100" height="100" fill="{TILE}"/>' if tile else ""
    font_size, y = (68, 74) if tile else (80, 79)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">{background}'
        f'<text x="50" y="{y}" font-family="Noto Color Emoji" font-size="{font_size}" text-anchor="middle">'
        f"{html.escape(emoji)}</text></svg>"
    )
    return bytes(
        resvg_py.svg_to_bytes(svg_string=svg, width=size, font_data=[_emoji_font()[0]], skip_system_fonts=True)
    )


def ico(images: dict[int, bytes]) -> bytes:
    """Pack square PNG files, by size in pixels, into one ICO file. Sizes must be below 256."""
    offset = 6 + 16 * len(images)
    entries = b""
    for size, png in images.items():
        entries += struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(png), offset)
        offset += len(png)
    return struct.pack("<HHH", 0, 1, len(images)) + entries + b"".join(images.values())


def build_favicon(output_dir: Path, site: SiteConfig) -> tuple[list[Path], list[str]]:
    """Write the icons and set ``site.bitmap_favicon``. Returns (written paths, warnings)."""
    if not site.emoji_favicon:
        return [], []
    if not can_draw(site.emoji_favicon):
        return [], [f"emoji_favicon: {site.emoji_favicon} is not an emoji that Paulblish can draw, no /{ICO_NAME}"]

    files = {
        ICO_NAME: ico({size: _draw(site.emoji_favicon, size) for size in ICO_SIZES}),
        APPLE_NAME: _draw(site.emoji_favicon, APPLE_SIZE, tile=True),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (output_dir / name).write_bytes(data)
    # Browsers keep icons for a long time: a new icon gets a new URL
    site.bitmap_favicon = hashlib.sha256(files[ICO_NAME]).hexdigest()[:8]
    return [output_dir / name for name in files], []
