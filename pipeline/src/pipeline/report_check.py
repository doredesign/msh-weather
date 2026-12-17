"""Check a reported depth's phrase before it is stored or shown.

The phrase is text copied from someone else's page, so it is untrusted
(CLAUDE.md): a length limit, plain characters only, and no markup, entities,
links or control characters, as note_check.py holds notes to. A phrase that
fails is refused and its report is not stored.
"""

import re

from pipeline.note_check import FORBIDDEN
from pipeline.report_settings import PHRASE_MAX_CHARS, PHRASE_MIN_CHARS

# Letters, digits, spaces and the punctuation a depth is written with: the
# inch and foot marks in their plain and typographic forms.
PLAIN_PHRASE = re.compile(r"""[A-Za-z0-9 .,:;'"()/\u2019\u201d\u2032\u2033-]+""")

# The page's style has no double dashes, quoted text included.
DOUBLE_DASH = "--"


class ReportRejectedError(ValueError):
    """A phrase that must not be stored or reach the page."""


def check_phrase(phrase: str, where: str) -> str:
    """The phrase unchanged if it passes; raises ReportRejectedError naming what failed."""
    if not PHRASE_MIN_CHARS <= len(phrase) <= PHRASE_MAX_CHARS:
        raise ReportRejectedError(
            f"{where}: phrase length {len(phrase)} outside {PHRASE_MIN_CHARS} to {PHRASE_MAX_CHARS}"
        )
    if phrase != phrase.strip() or "  " in phrase:
        raise ReportRejectedError(f"{where}: phrase has stray spaces: {phrase!r}")
    if DOUBLE_DASH in phrase:
        raise ReportRejectedError(f"{where}: phrase has a double dash: {phrase!r}")
    for pattern, name in FORBIDDEN:
        if pattern.search(phrase):
            raise ReportRejectedError(f"{where}: phrase contains {name}: {phrase!r}")
    if not PLAIN_PHRASE.fullmatch(phrase):
        raise ReportRejectedError(f"{where}: phrase has a character outside plain text: {phrase!r}")
    return phrase
