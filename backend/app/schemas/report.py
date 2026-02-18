"""
Report schemas
"""
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class ReportCreate(BaseModel):
    """Report creation schema"""
    patient_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1, max_length=200)
    type: str = Field(..., pattern="^(lab_report|ai_summary|visit_summary|other)$")
    content: Dict[str, Any] = Field(default_factory=dict)
    attachment_url: Optional[str] = None


class ReportUpdate(BaseModel):
    """Report update schema"""
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    content: Optional[Dict[str, Any]] = None
    attachment_url: Optional[str] = None


class ReportRead(BaseModel):
    """Report read schema"""
    id: str
    patient_id: str
    title: str
    type: str
    content: Dict[str, Any]
    generated_at: datetime
    generated_by: Optional[str] = None
    attachment_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True







