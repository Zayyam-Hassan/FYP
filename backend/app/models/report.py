"""
Report model for MongoDB
"""
from datetime import datetime
from typing import Optional, Dict, Any
from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict


class Report(BaseModel):
    """Report document model"""
    _id: Optional[ObjectId] = Field(default_factory=ObjectId, alias="_id")
    patient_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1, max_length=200)
    type: str = Field(..., pattern="^(lab_report|ai_summary|visit_summary|other)$")
    content: Dict[str, Any] = Field(default_factory=dict)
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    generated_by: Optional[ObjectId] = None
    attachment_url: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
        json_encoders={ObjectId: str, datetime: lambda v: v.isoformat()}
    )







