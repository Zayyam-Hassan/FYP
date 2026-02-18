"""
Patient model for MongoDB
"""
from datetime import datetime
from typing import Optional, List
from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict


class Demographics(BaseModel):
    """Patient demographics"""
    age: int = Field(..., ge=0, le=150)
    gender: str = Field(..., pattern="^(Male|Female|Other)$")


class LabTests(BaseModel):
    """Lab test results"""
    hba1c: Optional[float] = Field(None, ge=0)
    glucose: Optional[float] = Field(None, ge=0)
    cholesterol: Optional[float] = Field(None, ge=0)
    hdl: Optional[float] = Field(None, ge=0)
    ldl: Optional[float] = Field(None, ge=0)
    triglycerides: Optional[float] = Field(None, ge=0)
    urea: Optional[float] = Field(None, ge=0)
    creatinine: Optional[float] = Field(None, ge=0)


class VitalSigns(BaseModel):
    """Vital signs"""
    bmi: Optional[float] = Field(None, ge=0)
    systolic_bp: Optional[int] = Field(None, ge=50, le=250)
    diastolic_bp: Optional[int] = Field(None, ge=30, le=150)


class Patient(BaseModel):
    """Patient document model"""
    _id: Optional[ObjectId] = Field(default_factory=ObjectId, alias="_id")
    patient_id: str = Field(..., min_length=1, max_length=100)
    demographics: Demographics
    lab_tests: Optional[LabTests] = None
    vital_signs: Optional[VitalSigns] = None
    conditions: List[str] = Field(default_factory=list)
    neo4j_patient_uri: Optional[str] = None
    created_by_user_id: Optional[ObjectId] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
        json_encoders={ObjectId: str, datetime: lambda v: v.isoformat()}
    )







