"""
Appointment schemas
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class AppointmentCreate(BaseModel):
    """Appointment creation schema"""
    patient_id: str = Field(..., min_length=1)
    doctor_id: str = Field(..., min_length=1)
    scheduled_at: datetime
    status: str = Field(default="scheduled", pattern="^(scheduled|completed|cancelled|no_show)$")
    reason: str = Field(..., min_length=1)
    notes: Optional[str] = None


class AppointmentUpdate(BaseModel):
    """Appointment update schema"""
    scheduled_at: Optional[datetime] = None
    status: Optional[str] = Field(None, pattern="^(scheduled|completed|cancelled|no_show)$")
    reason: Optional[str] = Field(None, min_length=1)
    notes: Optional[str] = None


class AppointmentRead(BaseModel):
    """Appointment read schema"""
    id: str
    patient_id: str
    doctor_id: str
    scheduled_at: datetime
    status: str
    reason: str
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True







