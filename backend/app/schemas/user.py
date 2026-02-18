"""
User schemas
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class UserBase(BaseModel):
    """Base user schema"""
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    role: str = Field(..., pattern="^(doctor|admin|patient)$")


class UserCreate(UserBase):
    """User creation schema"""
    password: str = Field(..., min_length=6)


class UserInDB(UserBase):
    """User in database schema"""
    password_hash: str
    created_at: datetime
    updated_at: datetime


class UserRead(UserBase):
    """User read schema (response)"""
    id: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True







