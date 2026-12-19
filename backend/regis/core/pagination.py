"""Cursor-based pagination (doc 08 §6).

Stable, stateless pagination using opaque cursors. Encodes (last_id, last_sort_value)
to avoid OFFSET/LIMIT performance issues on large tables.
Also provides simple offset/limit pagination for compatibility.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, TypeVar

from pydantic import BaseModel, Field
from sqlalchemy import func

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession
    from sqlalchemy.sql import Select

T = TypeVar("T")

@dataclass(slots=True, frozen=True)
class Cursor:
    """Opaque cursor for pagination. Encodes last seen ID + sort value."""

    last_id: str  # UUID as string
    last_sort: Any = None  # secondary sort value (timestamp, score, etc.)

    def encode(self) -> str:
        payload = {"id": self.last_id, "sort": self.last_sort}
        return base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()

    @classmethod
    def decode(cls, encoded: str) -> Cursor | None:
        try:
            data = json.loads(base64.urlsafe_b64decode(encoded.encode()).decode())
            return cls(last_id=data["id"], last_sort=data.get("sort"))
        except Exception:
            return None


class PageParams(BaseModel, frozen=True):
    """Request parameters for cursor pagination."""

    limit: int = Field(default=50, ge=1, le=200)
    cursor: str | None = None
    sort: str = Field(default="created_at", pattern="^[a-z_]+$")
    order: str = Field(default="desc", pattern="^(asc|desc)$")


class Page[T](BaseModel):
    """Response envelope for paginated results."""

    items: list[T]
    next_cursor: str | None = None
    has_more: bool = False


def apply_cursor_pagination(
    query: Select,  # SQLAlchemy select()
    model,  # SQLAlchemy model class
    params: PageParams,
    *,
    id_column: str = "id",
    sort_column: str | None = None,
):
    """Apply cursor pagination to a SQLAlchemy query. Returns (query, cursor_obj)."""
    cursor_obj = Cursor.decode(params.cursor) if params.cursor else None

    sort_col = getattr(model, sort_column or params.sort)
    id_col = getattr(model, id_column)

    if cursor_obj:
        # Cursor encodes the LAST item seen; we want items AFTER it
        if params.order == "asc":
            query = query.where(
                (sort_col > cursor_obj.last_sort)
                | ((sort_col == cursor_obj.last_sort) & (id_col > cursor_obj.last_id))
            )
        else:
            query = query.where(
                (sort_col < cursor_obj.last_sort)
                | ((sort_col == cursor_obj.last_sort) & (id_col < cursor_obj.last_id))
            )

    # Order by sort column then ID for stability
    if params.order == "asc":
        query = query.order_by(sort_col.asc(), id_col.asc())
    else:
        query = query.order_by(sort_col.desc(), id_col.desc())

    # Fetch limit + 1 to detect has_more
    query = query.limit(params.limit + 1)
    return query, cursor_obj


def build_page[T](items: list[T], params: PageParams, *, id_getter=lambda x: x.id) -> Page[T]:
    """Build Page response from fetched items (limit+1 fetched)."""
    has_more = len(items) > params.limit
    if has_more:
        items = items[: params.limit]

    next_cursor = None
    if has_more and items:
        last = items[-1]
        next_cursor = Cursor(last_id=str(id_getter(last))).encode()

    return Page(items=items, next_cursor=next_cursor, has_more=has_more)


async def paginate(
    db: AsyncSession,
    query: Select,
    page: int = 1,
    page_size: int = 20,
    response_model: type[BaseModel] | None = None,
) -> dict[str, Any]:
    """Simple offset/limit pagination returning PaginatedResponse-compatible dict."""
    # Get total count
    count_query = query.with_only_columns(func.count()).order_by(None)
    total = await db.scalar(count_query) or 0

    # Apply pagination
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    # Execute
    result = await db.execute(query)
    items = result.scalars().all()

    # Convert to response model if provided
    if response_model:
        items = [response_model.model_validate(item) for item in items]

    total_pages = (total + page_size - 1) // page_size

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }