import re
import tomllib
from pathlib import Path

import frontmatter as fm

from paulblish.models import SiteConfig

REQUIRED_FIELDS = ("title", "base_url", "description", "author")


def _find_home(source_dir: Path) -> Path | None:
    """Find Home.md (case-insensitive) at the source root."""
    for candidate in source_dir.iterdir():
        if candidate.is_file() and candidate.stem.lower() == "home" and candidate.suffix.lower() == ".md":
            return candidate
    return None


def _load_from_toml(toml_path: Path) -> dict:
    """Parse site.toml and return the [site] table as a dict."""
    try:
        with open(toml_path, "rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(f"Error: Failed to parse {toml_path}\n       {e}") from e

    if "site" not in data:
        raise SystemExit(f"Error: {toml_path} is missing the required [site] table.")

    return data["site"]


def _load_from_home(home_path: Path) -> dict:
    """Parse Home.md frontmatter and return site config fields as a dict."""
    try:
        post = fm.load(home_path)
    except Exception as e:
        raise SystemExit(f"Error: Failed to parse frontmatter in {home_path}\n       {e}") from e

    return dict(post.metadata)


def _validate_and_build(site: dict, source_label: str, **overrides: str) -> SiteConfig:
    """Validate required fields and return a SiteConfig. source_label is used in error messages."""
    for field in REQUIRED_FIELDS:
        if field not in site:
            raise SystemExit(
                f"Error: Missing required config field '{field}' in {source_label}\n"
                f"       Add '{field}' to your site.toml or Home.md frontmatter.\n"
                f"       See: https://github.com/phalt/paulblish#site-configuration"
            )

    for key, value in overrides.items():
        if value is not None:
            site[key] = value

    base_url = str(site["base_url"]).rstrip("/")
    cname = site.get("cname", "")
    if not base_url.startswith(("http://", "https://")) and cname:
        base_url = f"https://{cname}"

    return SiteConfig(
        title=site["title"],
        base_url=base_url,
        description=site["description"],
        author=site["author"],
        cname=cname,
        avatar=site.get("avatar", ""),
        github=site.get("github", ""),
        bluesky=site.get("bluesky", ""),
        email=site.get("email", ""),
        kofi=site.get("kofi", ""),
        emoji_favicon=site.get("emoji_favicon", ""),
        comments=_comments_owner(site.get("comments"), base_url, source_label),
        slides_directory=_slides_directory(site.get("slides_directory")),
        slides_css=_slides_css(site.get("slides_css")),
    )


def _comments_owner(value, base_url: str, source_label: str) -> str:
    """The owner's DID. Handles are refused, because they can move to another account."""
    owner = str(value or "").strip()
    if not owner:
        return ""
    if not re.fullmatch(r"did:(plc:[a-z2-7]{24}|web:[A-Za-z0-9.-]+)", owner):
        raise SystemExit(
            f"Error: 'comments' in {source_label} must be your AT Protocol DID, not '{owner}'\n"
            '       It looks like "did:plc:" and 24 letters and digits. Find yours at https://pdsls.dev'
        )
    if not re.fullmatch(r"https://[^/:]+(/.*)?", base_url):
        raise SystemExit(
            f"Error: 'comments' in {source_label} needs a base_url with https:// and no port, not '{base_url}'\n"
            "       AT Protocol sign-in does not work without it."
        )
    return owner


def _slides_directory(value) -> str:
    if value is None or str(value).strip() == "":
        return "slides"
    return str(value).strip().strip("/")


def _slides_css(value) -> list[str]:
    """slides_css may be one path, a comma-separated string, or a YAML/TOML list."""
    if not value:
        return []
    items = value if isinstance(value, list) else str(value).split(",")
    return [str(item).strip() for item in items if str(item).strip()]


SLIDES_KEYS = ("slides_directory", "slides_css")


def _home_slides_settings(home_path: Path | None) -> dict:
    """Slide settings always come from Home.md frontmatter when present, even with a site.toml."""
    if home_path is None:
        return {}
    try:
        metadata = fm.load(home_path).metadata
    except Exception:
        return {}
    return {key: metadata[key] for key in SLIDES_KEYS if key in metadata}


def load_config(source_dir: Path, **overrides: str | None) -> tuple[SiteConfig, str]:
    """Load site config from site.toml or Home.md frontmatter.

    Tries site.toml first. Falls back to Home.md frontmatter if site.toml is absent.
    Exits with code 1 if neither is found or required fields are missing.

    Returns (SiteConfig, source_label) where source_label is the filename used.
    """
    toml_path = source_dir / "site.toml"
    home_path = _find_home(source_dir)

    if toml_path.exists():
        site = {**_load_from_toml(toml_path), **_home_slides_settings(home_path)}
        return _validate_and_build(site, str(toml_path), **overrides), "site.toml"

    if home_path is not None:
        site = _load_from_home(home_path)
        return _validate_and_build(site, str(home_path), **overrides), home_path.name

    raise SystemExit(
        f"Error: No site configuration found in {source_dir}\n"
        "       Either create a site.toml file or add site config fields to your Home.md frontmatter:\n"
        "\n"
        "         title, base_url, description, author\n"
        "\n"
        "       See: https://github.com/phalt/paulblish#site-configuration"
    )
