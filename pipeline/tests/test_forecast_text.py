"""The NWS Area Forecast Discussion's parts, for offices that lay it out differently.

Holds a bug seen on 2026-12-07: Mount Adams' page showed Pendleton's whole
discussion as raw text ("000 FXUS66 KPDT ..."), because Pendleton writes
.KEY MESSAGES... where Portland writes .SYNOPSIS..., and a missing section
was read as the whole product.
"""

import json

import pytest

from pipeline import forecast_fetch, forecast_text

PENDLETON = """000
FXUS66 KPDT 071803
AFDPDT

Area Forecast Discussion
National Weather Service Pendleton OR
1003 AM PST Mon Dec 7 2026

.KEY MESSAGES...
- Low stratus, fog, and freezing fog to impact lower elevations
  at times today.

- Unsettled weather conditions will return by Tuesday, with
  increasing winter weather concerns in the Cascades Thursday.

&&

.DISCUSSION...
Stratus has persisted overnight in south-central Washington.

Snow levels fall to 3000 feet Thursday, with heavy snow in the Cascades.

&&
"""
PRODUCT_ID = "pdt-1"


def fake_get(text: str) -> object:
    def get(url: str, *_args: object, **_kwargs: object) -> bytes:
        if url.endswith(PRODUCT_ID):
            return json.dumps(
                {"productText": text, "issuanceTime": "2026-12-07T18:03:00+00:00"}
            ).encode()
        return json.dumps({"@graph": [{"id": PRODUCT_ID}]}).encode()

    return get


def test_a_discussion_without_a_synopsis_gives_its_key_messages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(forecast_fetch, "get", fake_get(PENDLETON))
    discussion = forecast_text.fetch_afd("PDT")
    assert "FXUS66" not in discussion["synopsis"]
    assert discussion["synopsis"] == (
        "Low stratus, fog, and freezing fog to impact lower elevations at times today. "
        "Unsettled weather conditions will return by Tuesday, with increasing winter "
        "weather concerns in the Cascades Thursday."
    )
    assert discussion["cascades"] == [
        "Snow levels fall to 3000 feet Thursday, with heavy snow in the Cascades."
    ]


def test_a_discussion_without_a_discussion_section_gives_no_paragraphs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(forecast_fetch, "get", fake_get(".SYNOPSIS...\nDry and cold.\n&&\n"))
    discussion = forecast_text.fetch_afd("PQR")
    assert discussion["synopsis"] == "Dry and cold."
    assert discussion["cascades"] == []
