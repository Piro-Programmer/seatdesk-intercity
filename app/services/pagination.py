"""Paging helpers shared by every list endpoint."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def count_rows(db: Session, stmt) -> int:
    """Number of rows the statement would return, before paging."""
    return db.scalar(select(func.count()).select_from(stmt.subquery()))


def paginate(db: Session, stmt, order_by, page: int, limit: int):
    """Return (items, total) for one page of `stmt`, sorted by `order_by`."""
    total = count_rows(db, stmt)
    items = db.scalars(stmt.order_by(order_by).offset((page - 1) * limit).limit(limit)).all()
    return items, total
