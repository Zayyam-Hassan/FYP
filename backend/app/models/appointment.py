"""
Appointment model for MongoDB
"""
from datetime import datetime
from typing import Optional
from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict


class Appointment(BaseModel):
    """Appointment document model"""
    _id: Optional[ObjectId] = Field(default_factory=ObjectId, alias="_id")
    patient_id: str = Field(..., min_length=1)
    doctor_id: str = Field(..., min_length=1)
    scheduled_at: datetime
    status: str = Field(..., pattern="^(scheduled|completed|cancelled|no_show)$")
    reason: str = Field(..., min_length=1)
    notes: Optional[str] = None
    created_by_user_id: Optional[ObjectId] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
        json_encoders={ObjectId: str, datetime: lambda v: v.isoformat()}
    )







