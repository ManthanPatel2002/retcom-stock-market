"""Stable error codes for LLM failures. Messages never carry a prompt, a key or a response body."""

from __future__ import annotations

from typing import Literal

Code = Literal[
    "not_configured",  # no OPENROUTER_API_KEY
    "auth",  # the key was refused
    "budget",  # this session's or today's request limit is used up
    "no_model",  # no configured model is available, free and healthy
    "rate_limited",
    "timeout",
    "connection",
    "provider_error",
    "bad_request",
    "invalid_output",
    "prompt_too_large",
    "cancelled",  # the reader went away before the answer was complete
]
# Worth another try later; everything else fails the same way again.
TRANSIENT: frozenset[Code] = frozenset(
    {"rate_limited", "timeout", "connection", "provider_error", "invalid_output"}
)
TEXT: dict[Code, str] = {
    "not_configured": "OpenRouter is not set up: add OPENROUTER_API_KEY to stock-market/.env",
    "auth": "OpenRouter refused the API key",
    "budget": "the LLM request limit for this session or day is used up",
    "no_model": "no configured free model is available right now",
    "rate_limited": "OpenRouter's rate limit was reached",
    "timeout": "the model did not answer in time",
    "connection": "OpenRouter could not be reached",
    "provider_error": "the model provider failed",
    "bad_request": "OpenRouter refused the request",
    "invalid_output": "the model's answer did not match the required format",
    "prompt_too_large": "the evidence is larger than the prompt limit",
    "cancelled": "the request was stopped",
}


class LlmError(Exception):
    def __init__(self, code: Code, http_status: int | None = None) -> None:
        super().__init__(TEXT[code])
        self.code: Code = code
        self.http_status = http_status

    @property
    def transient(self) -> bool:
        return self.code in TRANSIENT
