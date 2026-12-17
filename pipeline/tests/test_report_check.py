import pytest

from pipeline.report_check import ReportRejectedError, check_phrase


@pytest.mark.parametrize(
    "phrase",
    [
        'about 8" of snow at Marble Mountain',
        "about a foot of snow at Marble Mtn",
        "2 ft. of snow, settling",
        "8\N{DOUBLE PRIME} of snow (packed)",
        "3\N{RIGHT SINGLE QUOTATION MARK} of snow at the sno-park",
    ],
)
def test_plain_phrases_pass_unchanged(phrase: str) -> None:
    assert check_phrase(phrase, "test") == phrase


@pytest.mark.parametrize(
    ("phrase", "reason"),
    [
        ("8", "phrase length 1 outside 2 to 60"),
        ("8 inches " + "x" * 60, "phrase length 69 outside 2 to 60"),
        (" 8 inches", "stray spaces"),
        ("8  inches", "stray spaces"),
        ("8 inches -- deep", "double dash"),
        ("8 inches <b>deep</b>", "an angle bracket"),
        ("8 inches &amp; more", "an HTML entity"),
        ("8 inches, see fs.usda.gov", "a link"),
        ("8 inches\x07deep", "a control character"),
        ("8 inches \N{EM DASH} deep", "a character outside plain text"),
        ("8 inches! deep", "a character outside plain text"),
    ],
)
def test_phrases_that_are_refused(phrase: str, reason: str) -> None:
    with pytest.raises(ReportRejectedError, match=reason):
        _ = check_phrase(phrase, "test")
