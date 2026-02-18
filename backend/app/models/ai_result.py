"""
AI Result model for MongoDB
"""
from datetime import datetime
from typing import Optional, Dict, Any
from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict


class AIResult(BaseModel):
    """AI Result document model"""
    _id: Optional[ObjectId] = Field(default_factory=ObjectId, alias="_id")
    patient_id: str = Field(..., min_length=1)
    appointment_id: Optional[str] = None
    type: str = Field(..., pattern="^(risk_prediction|medication_compatibility)$")
    input: Dict[str, Any] = Field(default_factory=dict)
    output: Dict[str, Any] = Field(default_factory=dict)
    model_version: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
        json_encoders={ObjectId: str, datetime: lambda v: v.isoformat()}
    )







