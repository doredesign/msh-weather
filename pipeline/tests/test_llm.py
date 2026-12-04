"""The real SDK client, with only its network faked by a mock transport."""

import anthropic
import httpx2
import pytest

from pipeline.json_shape import as_object, parse_json
from pipeline.llm import REPLY_SCHEMA, SummaryError, make_client, request_summary
from pipeline.settings import CLAUDE_EFFORT, DEFAULT_CLAUDE_MODEL

REPLY = '{"text": "No snow at the sno-park.", "date": "2026-12-03"}'


def message(content: list[dict[str, object]], stop_reason: str = "end_turn") -> dict[str, object]:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": DEFAULT_CLAUDE_MODEL,
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 120, "output_tokens": 30},
    }


def client_answering(
    status: int, body: dict[str, object], sent: list[httpx2.Request]
) -> anthropic.Anthropic:
    def handle(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        return httpx2.Response(status, json=body)

    transport = httpx2.MockTransport(handle)
    return anthropic.Anthropic(
        api_key="test-key-not-real",
        max_retries=0,
        http_client=anthropic.DefaultHttpxClient(transport=transport),
    )


def test_the_request_has_no_tools_and_asks_for_the_fixed_json_shape() -> None:
    sent: list[httpx2.Request] = []
    body = message(
        [
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "text", "text": REPLY},
        ]
    )
    client = client_answering(200, body, sent)
    assert request_summary(client, DEFAULT_CLAUDE_MODEL, "rules", "page") == REPLY
    payload = as_object(parse_json(sent[0].content, "request"), "request")
    assert payload["model"] == DEFAULT_CLAUDE_MODEL
    assert "tools" not in payload
    assert "temperature" not in payload
    assert payload["system"] == "rules"
    assert payload["messages"] == [{"role": "user", "content": "page"}]
    assert payload["output_config"] == {
        "effort": CLAUDE_EFFORT,
        "format": {"type": "json_schema", "schema": REPLY_SCHEMA},
    }


def test_a_refusal_is_a_failure() -> None:
    client = client_answering(200, message([], stop_reason="refusal"), [])
    with pytest.raises(SummaryError, match="stopped with refusal"):
        _ = request_summary(client, DEFAULT_CLAUDE_MODEL, "rules", "page")


def test_a_reply_cut_off_at_max_tokens_is_a_failure() -> None:
    body = message([{"type": "text", "text": '{"text": "No sn'}], stop_reason="max_tokens")
    with pytest.raises(SummaryError, match="stopped with max_tokens"):
        _ = request_summary(client_answering(200, body, []), DEFAULT_CLAUDE_MODEL, "r", "p")


def test_a_reply_without_exactly_one_text_block_is_a_failure() -> None:
    body = message([{"type": "text", "text": REPLY}, {"type": "text", "text": REPLY}])
    with pytest.raises(SummaryError, match="2 text blocks"):
        _ = request_summary(client_answering(200, body, []), DEFAULT_CLAUDE_MODEL, "r", "p")


def test_an_api_error_is_a_failure_naming_the_model() -> None:
    error: dict[str, object] = {
        "type": "error",
        "error": {"type": "overloaded_error", "message": "Overloaded"},
    }
    with pytest.raises(SummaryError, match=f"request with {DEFAULT_CLAUDE_MODEL}"):
        _ = request_summary(client_answering(529, error, []), DEFAULT_CLAUDE_MODEL, "r", "p")


def test_make_client_uses_the_key_given() -> None:
    assert make_client("test-key-not-real").api_key == "test-key-not-real"
