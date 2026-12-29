"""Comments on highlighted text, stored in readers' AT Protocol accounts (spec 8.19).

The build only writes static files. ``templates/static/comments.js`` reads and writes the comments in the browser.
"""

from pathlib import Path

from paulblish.models import SiteConfig

COLLECTION = "software.paulwrites.annotation"
HIDE_COLLECTION = "software.paulwrites.annotationHide"

METADATA_FILE = "oauth-client-metadata.json"
SIGN_IN_DIR = "comments-sign-in"

# Every permission the site can ask for. comments.js asks readers for the first collection only.
SCOPE = f"atproto repo:{COLLECTION}?action=create&action=delete repo:{HIDE_COLLECTION}?action=create&action=delete"

TEMPLATES = ("_comments.html", "comments_sign_in.html", "static/comments.js", "static/comments-auth.js")


def has_comments_templates(templates_dir: Path) -> bool:
    """False for custom template directories made before comments existed."""
    return all((templates_dir / name).is_file() for name in TEMPLATES)


def client_metadata(site: SiteConfig) -> dict:
    """The OAuth client metadata document. AT Protocol servers fetch it, and its URL is the client's id."""
    return {
        "client_id": f"{site.base_url}/{METADATA_FILE}",
        "client_name": site.title,
        "client_uri": site.base_url,
        "redirect_uris": [f"{site.base_url}/{SIGN_IN_DIR}/"],
        "scope": SCOPE,
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
        "application_type": "web",
        "dpop_bound_access_tokens": True,
    }
