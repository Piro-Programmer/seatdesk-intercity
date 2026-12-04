"""Assistant layer: free-text trip search and advisory (policy) search."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from advisories import ADVISORIES
from app.algorithms import cosine_similarity
from app.llm_client import LLMError, extract_trip_query
from app.models import Trip
from app.schemas import AdvisoryHit, AiSearchOut
from app.services.pagination import count_rows
from app.services.trips import to_trip_items, upcoming_trips_query
from mock_llm import mock_embed

AI_SEARCH_RESULTS = 5  # how many matching trips /ai/search returns


# ---------------------------------------------------------------- free-text trip search

def ai_search(db: Session, text: str) -> AiSearchOut:
    try:
        parsed = extract_trip_query(text)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    # Same filters as GET /trips.
    stmt = upcoming_trips_query(parsed.origin, parsed.destination, parsed.bus_type,
                                parsed.max_fare_inr)
    total = count_rows(db, stmt)
    trips = db.scalars(stmt.order_by(Trip.id).limit(AI_SEARCH_RESULTS)).all()
    return AiSearchOut(parsed=parsed, total=total, trips=to_trip_items(db, trips))


# ---------------------------------------------------------------- advisory search

# Each advisory is embedded once, when the module is first imported.
_ADVISORY_VECTORS = [(a, mock_embed(a["title"] + " " + a["text"])) for a in ADVISORIES]


def search_advisories(query: str, top_k: int) -> list[AdvisoryHit]:
    query_vector = mock_embed(query)
    hits = [AdvisoryHit(id=a["id"], title=a["title"],
                        score=round(cosine_similarity(query_vector, vector), 4))
            for a, vector in _ADVISORY_VECTORS]
    hits.sort(key=lambda h: (-h.score, h.id))  # best score first; ties by lower id
    return hits[:top_k]
