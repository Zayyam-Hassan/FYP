"""
Pagination utilities
"""
from typing import Generic, TypeVar, Optional
from pydantic import BaseModel

T = TypeVar('T')


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response schema"""
    items: list[T]
    total: int
    page: int
    limit: int
    pages: int


def calculate_pages(total: int, limit: int) -> int:
    """Calculate total pages"""
    if limit <= 0:
        return 0
    return (total + limit - 1) // limit







