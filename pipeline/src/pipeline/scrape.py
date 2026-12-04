"""The one module that reads HTML: a page's main text, as plain words."""

import re

from bs4 import BeautifulSoup, Tag

# Parts of a page that are never its content.
NON_CONTENT_TAGS = (
    "script",
    "style",
    "noscript",
    "svg",
    "nav",
    "header",
    "footer",
    "form",
    "iframe",
    "template",
)
MAIN_TAG = "main"
BODY_TAG = "body"
WHITESPACE = re.compile(r"\s+")


def page_text(html: str) -> str:
    """The text of the page's <main> (or <body>), whitespace collapsed."""
    soup = _content_only(html)
    root = soup.find(MAIN_TAG) or soup.find(BODY_TAG)
    container = root if isinstance(root, Tag) else soup
    return WHITESPACE.sub(" ", container.get_text(" ", strip=True)).strip()


def markup_text(html: str) -> str:
    """Text of an HTML fragment, such as a feed entry's content."""
    return WHITESPACE.sub(" ", _content_only(html).get_text(" ", strip=True)).strip()


def _content_only(html: str) -> BeautifulSoup:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(NON_CONTENT_TAGS):
        tag.decompose()
    return soup
