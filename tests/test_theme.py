"""The pictures and the motion of the default theme (spec 6.1)."""

import re
from pathlib import Path

import pytest
from PIL import Image

STATIC = Path(__file__).parent.parent / "templates" / "static"
CSS = re.sub(r"/\*.*?\*/", "", (STATIC / "style.css").read_text(), flags=re.S)
IMAGES = STATIC / "images"
MOVING = ("sky", "sky-phone", "station")


def _without_motion_blocks() -> str:
    """style.css as it applies with prefers-reduced-motion: reduce."""
    css = CSS
    while match := re.search(r"@media [^{]*prefers-reduced-motion: no-preference\) \{", css):
        depth, end = 1, match.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        css = css[: match.start()] + css[end:]
    return css


def test_nothing_moves_with_reduced_motion():
    still = _without_motion_blocks()
    assert ".avif" not in still
    assert not re.search(r"animation(-name)?:", still)
    for name in MOVING:
        assert f"images/{name}.webp" in still


@pytest.mark.parametrize("name", MOVING)
def test_moving_pictures_lie_on_their_still_picture(name):
    with Image.open(IMAGES / f"{name}.webp") as still:
        size = still.size
    with Image.open(IMAGES / f"{name}.avif") as moving:
        assert moving.size == size
        assert moving.n_frames > 100
    assert f'image-set(url(images/{name}.avif) type("image/avif")' in CSS


def test_ship_frames_have_the_size_that_the_css_expects():
    width, height = map(int, re.search(r"aspect-ratio: (1000) / (\d+);", CSS).groups())
    with Image.open(IMAGES / "kestrel.webp") as ship:
        assert ship.size == (width, height * 4)


def test_images_are_small_enough_for_a_phone():
    assert sum(path.stat().st_size for path in IMAGES.iterdir()) < 900_000
