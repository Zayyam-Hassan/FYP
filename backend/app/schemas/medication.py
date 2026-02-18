"""
Medication schemas
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class MedicationCreate(BaseModel):
    """Medication creation schema"""
    medication_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=200)
    brand_name: Optional[str] = None
    description: Optional[str] = None
    side_effects: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    how_to_use: Optional[str] = None


class MedicationUpdate(BaseModel):
    """Medication update schema"""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    brand_name: Optional[str] = None
    description: Optional[str] = None
    side_effects: Optional[List[str]] = None
    warnings: Optional[List[str]] = None
    how_to_use: Optional[str] = None


class MedicationRead(BaseModel):
    """Medication read schema"""
    id: str
    medication_id: str
    name: str
    brand_name: Optional[str] = None
    description: Optional[str] = None
    side_effects: List[str]
    warnings: List[str]
    how_to_use: Optional[str] = None
    neo4j_medication_uri: Optional[str] = None
    neo4j_node_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True







