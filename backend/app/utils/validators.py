"""
Validation utilities
"""
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorDatabase


async def check_unique_field(
    db: AsyncIOMotorDatabase,
    collection_name: str,
    field_name: str,
    value: str,
    exclude_id: Optional[str] = None
) -> bool:
    """
    Check if a field value is unique in a collection
    Returns True if unique, False if duplicate
    """
    query = {field_name: value}
    if exclude_id:
        query["_id"] = {"$ne": exclude_id}
    
    existing = await db[collection_name].find_one(query)
    return existing is None







