"""Bitmap icons drawn from ``emoji_favicon``: ``/favicon.ico`` and ``/apple-touch-icon.png``.

Browsers can show an SVG icon, but Bluesky, iOS and others need a bitmap file they can download.
"""

from __future__ import annotations

import html
import struct
from pathlib import Path

import resvg_py

from paulblish.models import SiteConfig

ICO_NAME = "favicon.ico"
APPLE_NAME = "apple-touch-icon.png"
ICO_SIZES = (16, 32, 48)
APPLE_SIZE = 180
TILE = "#110c26"  # --bg in style.css. iOS shows transparent areas as black


def _draw(emoji: str, size: int, tile: bool = False) -> bytes:
    background = f'<rect width="100" height="100" fill="{TILE}"/>' if tile else ""
    font_size, y = (68, 74) if tile else (80, 79)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">{background}'
        f'<text x="50" y="{y}" font-size="{font_size}" text-anchor="middle">{html.escape(emoji)}</text></svg>'
    )
    return bytes(resvg_py.svg_to_bytes(svg_string=svg, width=size))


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
    # A character that no font on this machine has is drawn as nothing
    if _draw(site.emoji_favicon, 48) == _draw("", 48):
        return [], [f"emoji_favicon: no font on this machine can draw {site.emoji_favicon}, so /{ICO_NAME} is missing"]

    files = {
        ICO_NAME: ico({size: _draw(site.emoji_favicon, size) for size in ICO_SIZES}),
        APPLE_NAME: _draw(site.emoji_favicon, APPLE_SIZE, tile=True),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (output_dir / name).write_bytes(data)
    site.bitmap_favicon = True
    return [output_dir / name for name in files], []
