"""RID generation, link rewriting, and pixel rendering.

When a campaign is rendered for a specific Result, we:
  1. Inject the recipient's RID into every link via the {{.URL}} template variable
     (Gophish-equivalent) and as a query parameter on absolute links.
  2. Append a 1x1 tracking pixel (<img>) pointing at /t/<rid>/open.png.

The link rewriter is a defence-in-depth measure for templates that hand-roll
their <a href> tags without using {{.URL}}.
"""
from __future__ import annotations

from typing import Iterable
from urllib.parse import urlencode, urlparse, urlunparse, parse_qsl

from bs4 import BeautifulSoup
from jinja2 import Environment, BaseLoader, select_autoescape


_jinja_env = Environment(
    loader=BaseLoader(),
    autoescape=select_autoescape(["html", "xml"]),
)


def render_template_for_target(html: str, context: dict) -> str:
    """Render Jinja2 template body with per-target context."""
    template = _jinja_env.from_string(html)
    return template.render(**context)


def build_click_url(base_url: str, rid: str) -> str:
    return f"{base_url}/c/{rid}"


def build_pixel_url(base_url: str, rid: str) -> str:
    return f"{base_url}/t/{rid}/open.png"


def rewrite_links_and_inject_pixel(html: str, base_url: str, rid: str,
                                    domains_to_rewrite: Iterable[str] = ()) -> str:
    """Rewrite outbound links and ensure a tracking pixel is present.

    Links whose hostname matches an entry in `domains_to_rewrite` (or which are
    relative URLs starting with '/') are rewritten to the per-recipient click URL.
    All other links are left untouched, on the principle that we should not
    silently rewrite legitimate external URLs included in a template.
    """
    soup = BeautifulSoup(html, "html.parser")
    click_url = build_click_url(base_url, rid)

    rewrite_set = {d.lower() for d in domains_to_rewrite}
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href:
            continue
        parsed = urlparse(href)
        host = (parsed.netloc or "").lower()
        if (not parsed.netloc and href.startswith("/")) or host in rewrite_set:
            a["href"] = click_url
        elif host and any(host.endswith("." + d) or host == d for d in rewrite_set):
            a["href"] = click_url

    # Inject pixel if not already present.
    pixel_src = build_pixel_url(base_url, rid)
    existing = soup.find("img", src=pixel_src)
    if not existing:
        body = soup.find("body") or soup
        pixel = soup.new_tag("img", src=pixel_src, width="1", height="1",
                             alt="", style="display:block;border:0;outline:none;")
        body.append(pixel)

    return str(soup)


def append_query(url: str, params: dict) -> str:
    """Append/merge query parameters to a URL."""
    parsed = urlparse(url)
    existing = dict(parse_qsl(parsed.query))
    existing.update(params)
    return urlunparse(parsed._replace(query=urlencode(existing)))
