"""
Medication model for MongoDB
"""
from datetime import datetime
from typing import Optional, List
from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict


class Medication(BaseModel):
    """Medication document model"""
    _id: Optional[ObjectId] = Field(default_factory=ObjectId, alias="_id")
    medication_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=200)
    brand_name: Optional[str] = None
    description: Optional[str] = None
    side_effects: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    how_to_use: Optional[str] = None
    neo4j_medication_uri: Optional[str] = None
    neo4j_node_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
        json_encoders={ObjectId: str, datetime: lambda v: v.isoformat()}
    )







