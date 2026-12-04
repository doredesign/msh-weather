"""The one module that calls the Claude API. It only ever summarizes text.

The client is passed in, so tests hand it a client whose network is faked.
One Messages request per call: no tools, a fixed JSON reply shape.
"""

import anthropic
from anthropic.types import TextBlock

from pipeline.settings import CLAUDE_EFFORT, CLAUDE_MAX_TOKENS, CLAUDE_TIMEOUT_S, ReplyField

END_TURN = "end_turn"

REPLY_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        ReplyField.TEXT.value: {"type": "string"},
        ReplyField.DATE.value: {"type": "string", "format": "date"},
    },
    "required": [ReplyField.TEXT.value, ReplyField.DATE.value],
    "additionalProperties": False,
}


class SummaryError(Exception):
    """The Claude API gave no usable reply."""


def make_client(api_key: str) -> anthropic.Anthropic:
    """A client for the key given; the key is never logged or written."""
    return anthropic.Anthropic(api_key=api_key, timeout=CLAUDE_TIMEOUT_S)


def request_summary(client: anthropic.Anthropic, model: str, system: str, user: str) -> str:
    """The reply's JSON text, or SummaryError naming what went wrong."""
    try:
        message = client.messages.create(
            model=model,
            max_tokens=CLAUDE_MAX_TOKENS,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={
                "effort": CLAUDE_EFFORT,
                "format": {"type": "json_schema", "schema": REPLY_SCHEMA},
            },
        )
    except anthropic.APIError as error:
        raise SummaryError(f"Claude API request with {model}: {error}") from error
    if message.stop_reason != END_TURN:
        raise SummaryError(f"Claude API reply from {model} stopped with {message.stop_reason}")
    texts = [block.text for block in message.content if isinstance(block, TextBlock)]
    if len(texts) != 1:
        raise SummaryError(f"Claude API reply from {model} had {len(texts)} text blocks")
    return texts[0]
