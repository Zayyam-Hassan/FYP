"""
Doctor schemas
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class DoctorCreate(BaseModel):
    """Doctor creation schema"""
    doctor_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=200)
    specialization: str = Field(..., min_length=1, max_length=200)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None


class DoctorUpdate(BaseModel):
    """Doctor update schema"""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    specialization: Optional[str] = Field(None, min_length=1, max_length=200)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None


class DoctorRead(BaseModel):
    """Doctor read schema"""
    id: str
    doctor_id: str
    name: str
    specialization: str
    email: Optional[str] = None
    phone: Optional[str] = None
    neo4j_doctor_uri: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True







