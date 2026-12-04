"""Turns a traveller's sentence into a validated TripQuery.

LLM_MODE=mock (the default) uses the offline mock_parse_trip_request: no key, no network.
LLM_MODE=gemini (optional, not required by the brief) calls Google's hosted Gemini API.
"""
from pydantic import ValidationError

from app.core.config import GEMINI_API_KEY, LLM_MODE
from app.schemas.assistant import TripQuery
from mock_llm import mock_parse_trip_request

GEMINI_MODEL = "gemini-2.5-flash"
SYSTEM_INSTRUCTION = (
    "Extract a bus trip search from the user's sentence. Cities served: Bengaluru, Chennai, "
    "Hyderabad, Pune, Mumbai, Goa. Bus types: AC Sleeper, AC Seater, Non-AC Seater. "
    "Use null for anything not mentioned."
)


class LLMError(Exception):
    """The model gave an empty or invalid reply (the API answers 502)."""


def _ask_model(text: str) -> str:
    """Return the model's raw reply: a JSON string, or "" when nothing was understood."""
    if LLM_MODE == "mock":
        return mock_parse_trip_request(text)
    if LLM_MODE == "gemini":
        from google import genai  # optional dependency, imported only in this mode
        from google.genai import types

        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=text,
            config=types.GenerateContentConfig(response_mime_type="application/json",
                                               response_schema=TripQuery,
                                               system_instruction=SYSTEM_INSTRUCTION),
        )
        return response.text or ""
    raise LLMError(f"Unknown LLM_MODE: {LLM_MODE}")


def extract_trip_query(text: str) -> TripQuery:
    """Ask the model, then validate its reply before anything else uses it."""
    reply = _ask_model(text)
    if not reply or not reply.strip():
        raise LLMError("The model could not understand the request")
    try:
        return TripQuery.model_validate_json(reply)
    except ValidationError as exc:
        raise LLMError("The model returned an invalid reply") from exc
