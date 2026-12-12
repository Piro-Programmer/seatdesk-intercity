"""Model client entry point. The implementation lives in app/llm_client.py."""
from app.llm_client import LLMError, extract_trip_query

__all__ = ["extract_trip_query", "LLMError"]
