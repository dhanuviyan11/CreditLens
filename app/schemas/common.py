"""Shared Pydantic schemas (pagination, metadata)."""

from pydantic import BaseModel, Field


class PaginatedResponse[T](BaseModel):
    """Standard paginated list response."""

    items: list[T]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
