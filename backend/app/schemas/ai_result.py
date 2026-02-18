"""
AI Result schemas
"""
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class AIResultRead(BaseModel):
    """AI Result read schema"""
    id: str
    patient_id: str
    appointment_id: Optional[str] = None
    type: str
    input: Dict[str, Any]
    output: Dict[str, Any]
    model_version: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class RiskPredictionRequest(BaseModel):
    """Risk prediction request schema"""
    patient_id: str = Field(..., min_length=1)


class RiskPredictionResponse(BaseModel):
    """Risk prediction response schema"""
    patient_id: str
    risk_score: float = Field(..., ge=0, le=1)
    risk_class: str = Field(..., pattern="^(low|medium|high)$")
    confidence: float = Field(..., ge=0, le=1)
    factors: Dict[str, Any]
    recommendations: list[str]
    clinical_summary: str
    model_version: Optional[str] = None


class CompatibilityRequest(BaseModel):
    """Medication compatibility request schema"""
    patient_id: str = Field(..., min_length=1)
    medication_id: str = Field(..., min_length=1)


class CompatibilityResponse(BaseModel):
    """Medication compatibility response schema"""
    patient_id: str
    medication_id: str
    compatibility_score: float = Field(..., ge=-1, le=1)
    summary: str
    contraindications: list[str]
    interactions: list[str]


