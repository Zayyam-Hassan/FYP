"""
Patient schemas
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class DemographicsSchema(BaseModel):
    """Demographics schema"""
    age: int = Field(..., ge=0, le=150)
    gender: str = Field(..., pattern="^(Male|Female|Other)$")


class LabTestsSchema(BaseModel):
    """Lab tests schema"""
    hba1c: Optional[float] = Field(None, ge=0)
    glucose: Optional[float] = Field(None, ge=0)
    cholesterol: Optional[float] = Field(None, ge=0)
    hdl: Optional[float] = Field(None, ge=0)
    ldl: Optional[float] = Field(None, ge=0)
    triglycerides: Optional[float] = Field(None, ge=0)
    urea: Optional[float] = Field(None, ge=0)
    creatinine: Optional[float] = Field(None, ge=0)


class VitalSignsSchema(BaseModel):
    """Vital signs schema"""
    bmi: Optional[float] = Field(None, ge=0)
    systolic_bp: Optional[int] = Field(None, ge=50, le=250)
    diastolic_bp: Optional[int] = Field(None, ge=30, le=150)


class PatientCreate(BaseModel):
    """Patient creation schema"""
    patient_id: str = Field(..., min_length=1, max_length=100)
    demographics: DemographicsSchema
    lab_tests: Optional[LabTestsSchema] = None
    vital_signs: Optional[VitalSignsSchema] = None
    conditions: List[str] = Field(default_factory=list)


class PatientUpdate(BaseModel):
    """Patient update schema (all fields optional)"""
    demographics: Optional[DemographicsSchema] = None
    lab_tests: Optional[LabTestsSchema] = None
    vital_signs: Optional[VitalSignsSchema] = None
    conditions: Optional[List[str]] = None


class PatientRead(BaseModel):
    """Patient read schema (response)"""
    id: str
    patient_id: str
    demographics: DemographicsSchema
    lab_tests: Optional[LabTestsSchema] = None
    vital_signs: Optional[VitalSignsSchema] = None
    conditions: List[str]
    neo4j_patient_uri: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class PatientListItem(BaseModel):
    """Patient list item schema"""
    id: str
    patient_id: str
    demographics: DemographicsSchema
    conditions: List[str]
    created_at: datetime
    
    class Config:
        from_attributes = True







