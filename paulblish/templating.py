from collections import OrderedDict
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from paulblish.comments import SCOPE
from paulblish.models import Article, SiteConfig

DEFAULT_TEMPLATES = Path(__file__).parent.parent / "templates"

# Pele (https://pele.run) renders ```mermaid blocks client-side. Pinned to an exact release
# so a new upstream version can't change how published diagrams look without a rebuild.
PELE_VERSION = "1.7.0"
PELE_URL = f"https://cdn.jsdelivr.net/npm/pele@{PELE_VERSION}/dist/pele.js"

# Pyodide (https://pyodide.org) runs ```python run blocks in the reader's browser. Pinned like Pele.
# Its version is the Python version it ships: 314.x is Python 3.14.
PYODIDE_VERSION = "314.0.8"
PYODIDE_URL = f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/pyodide.mjs"


def _create_env(
    templates_dir: Path | list[Path] | None = None,
    static_files: dict[str, str] | None = None,
) -> Environment:
    """Create a Jinja2 environment with the given (or default) templates directory.

    A list of directories is searched in order.
    *static_files* maps an original static filename (e.g. ``style.css``) to its
    cache-busted output name (e.g. ``style.a3f9c2.css``). Templates resolve the
    mapping via the ``static_url`` global.
    """
    path = templates_dir if templates_dir else DEFAULT_TEMPLATES
    env = Environment(loader=FileSystemLoader(path), autoescape=False)
    env.filters["basename"] = lambda p: Path(p).name
    sf = static_files or {}
    env.globals["static_url"] = lambda name: sf.get(name, name)
    env.globals["pele_url"] = PELE_URL
    env.globals["pyodide_url"] = PYODIDE_URL
    return env


def _og_context(site: SiteConfig, article: Article | None = None) -> dict:
    """Build the page_title, page_description, page_url, page_image context used by Open Graph / Twitter tags."""
    page_title = article.title if article else site.title
    page_description = (article.description if article and article.description else None) or site.description
    page_url = (site.base_url + article.url_path) if article else site.base_url
    return {
        "page_title": page_title,
        "page_description": page_description,
        "page_url": page_url,
        "page_image": (article.social_image if article else "") or site.social_image,
    }


def render_article(
    article: Article,
    site: SiteConfig,
    templates_dir: Path | None = None,
    latest_articles: list[Article] | None = None,
    static_files: dict[str, str] | None = None,
) -> str:
    """Render a single article page. Uses home.html for the home article, article.html otherwise."""
    env = _create_env(templates_dir, static_files=static_files)
    template_name = "home.html" if article.is_home else "article.html"
    template = env.get_template(template_name)
    extra = {"latest_articles": latest_articles or []} if article.is_home else {}
    return template.render(article=article, site=site, **_og_context(site, article), **extra)


def render_tag_page(
    tag: str,
    articles: list[Article],
    site: SiteConfig,
    templates_dir: Path | None = None,
    static_files: dict[str, str] | None = None,
) -> str:
    """Render a tag listing page for a single tag."""
    env = _create_env(templates_dir, static_files=static_files)
    template = env.get_template("listing.html")
    sorted_articles = sorted(articles, key=lambda a: a.date, reverse=True)
    return template.render(title=f"#{tag}", articles=sorted_articles, site=site, **_og_context(site))


def render_section_listing(
    section: str,
    articles: list[Article],
    site: SiteConfig,
    templates_dir: Path | None = None,
    static_files: dict[str, str] | None = None,
) -> str:
    """Render a section listing page (e.g. /articles/ or /tools/) using the listing template."""
    env = _create_env(templates_dir, static_files=static_files)
    template = env.get_template("listing.html")
    sorted_articles = sorted(articles, key=lambda a: a.date, reverse=True)
    title = section.replace("-", " ").title()
    return template.render(title=title, articles=sorted_articles, site=site, **_og_context(site))


def render_slides_index(
    decks: list,
    site: SiteConfig,
    templates_dir: Path | None = None,
    static_files: dict[str, str] | None = None,
) -> str:
    """Render the slide deck index (/slides/), newest first.

    Custom template directories made before slide decks existed fall back to the default template.
    """
    if templates_dir is not None and not (templates_dir / "slides.html").is_file():
        templates_dir = None
    env = _create_env(templates_dir, static_files=static_files)
    template = env.get_template("slides.html")
    ordered = sorted(decks, key=lambda d: (d.date, d.url_path), reverse=True)
    context = _og_context(site)
    context["page_title"] = f"Slides — {site.title}"
    context["page_url"] = site.base_url + site.slides_url
    return template.render(title="Slides", decks=ordered, site=site, **context)


def render_404(
    site: SiteConfig,
    templates_dir: Path | None = None,
    static_files: dict[str, str] | None = None,
) -> str:
    """Render the 404 error page."""
    env = _create_env(templates_dir, static_files=static_files)
    template = env.get_template("404.html")
    return template.render(site=site, **_og_context(site))


def render_comments_sign_in(
    site: SiteConfig,
    templates_dir: Path | None = None,
    static_files: dict[str, str] | None = None,
) -> str:
    """Render the page that readers return to after they sign in to comment."""
    env = _create_env(templates_dir, static_files=static_files)
    return env.get_template("comments_sign_in.html").render(site=site, scope=SCOPE, **_og_context(site))


def render_all_pages(
    articles: list[Article],
    site: SiteConfig,
    templates_dir: Path | None = None,
    static_files: dict[str, str] | None = None,
) -> str:
    """Render the all-pages listing, grouped by path_prefix, sorted by date descending."""
    env = _create_env(templates_dir, static_files=static_files)
    template = env.get_template("all_pages.html")

    # Group articles by path_prefix, sorted by date descending within each group
    groups: OrderedDict[str, list[Article]] = OrderedDict()
    for article in sorted(articles, key=lambda a: (a.path_prefix, a.date), reverse=False):
        prefix = article.path_prefix
        if prefix not in groups:
            groups[prefix] = []
        groups[prefix].append(article)

    # Sort within each group by date descending
    for prefix in groups:
        groups[prefix].sort(key=lambda a: a.date, reverse=True)

    return template.render(groups=groups, site=site, **_og_context(site))
