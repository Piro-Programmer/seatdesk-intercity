from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas import AdvisoryHit, AiSearchIn, AiSearchOut
from app.services import assistant as assistant_service

router = APIRouter(tags=["assistant"])


@router.post("/ai/search", response_model=AiSearchOut)
def ai_search(body: AiSearchIn, db: Session = Depends(get_db)):
    return assistant_service.ai_search(db, body.query)


@router.get("/advisories/search", response_model=list[AdvisoryHit])
def advisories_search(
    q: str = Query(..., min_length=3),
    top_k: int = Query(3, ge=1, le=8),
):
    return assistant_service.search_advisories(q, top_k)
