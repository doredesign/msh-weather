from pathlib import Path

from pipeline.scrape import markup_text, page_text

FIXTURES = Path(__file__).parent / "fixtures"


def test_page_text_reads_main_and_drops_scripts_and_navigation() -> None:
    text = page_text((FIXTURES / "conditions_page.html").read_text(encoding="utf-8"))
    assert text.startswith("Current Conditions Conditions are dynamic")
    assert "Last update: November 27, 2026" in text
    assert "window.track" not in text
    assert "cookies" not in text
    assert "Copyright" not in text


def test_page_text_falls_back_to_the_body() -> None:
    html = "<html><body><nav>Menu</nav><p>Grooming   season\n 12/2-3/31</p></body></html>"
    assert page_text(html) == "Grooming season 12/2-3/31"


def test_page_text_of_a_bare_fragment() -> None:
    assert page_text("<p>Only a fragment</p>") == "Only a fragment"


def test_markup_text_strips_tags() -> None:
    assert markup_text("<p>Rain, then <b>colder</b> air.</p>") == "Rain, then colder air."


def test_markup_text_drops_scripts() -> None:
    assert markup_text("<p>Snow</p><script>alert(1)</script>") == "Snow"
