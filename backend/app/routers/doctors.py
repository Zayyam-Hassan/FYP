"""
Doctor routes - NO AUTHENTICATION
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.core.db import get_database
from app.schemas.doctor import DoctorCreate, DoctorUpdate, DoctorRead
from app.utils.pagination import PaginatedResponse, calculate_pages
from app.utils.validators import check_unique_field

router = APIRouter(tags=["doctors"])


@router.post("", response_model=DoctorRead, status_code=status.HTTP_201_CREATED)
async def create_doctor(
    doctor_data: DoctorCreate,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Create a new doctor"""
    # Check if doctor_id is unique
    if not await check_unique_field(db, "doctors", "doctor_id", doctor_data.doctor_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Doctor with ID '{doctor_data.doctor_id}' already exists"
        )
    
    # Create doctor document
    doctor_doc = doctor_data.model_dump()
    doctor_doc["created_at"] = datetime.utcnow()
    doctor_doc["updated_at"] = datetime.utcnow()
    
    result = await db.doctors.insert_one(doctor_doc)
    doctor_doc["_id"] = result.inserted_id
    doctor_doc["id"] = str(result.inserted_id)
    
    return DoctorRead(**doctor_doc)


@router.get("", response_model=PaginatedResponse[DoctorRead])
async def list_doctors(
    search: Optional[str] = Query(None, description="Search by name or specialization"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """List doctors with pagination and search"""
    query = {}
    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"specialization": {"$regex": search, "$options": "i"}}
        ]
    
    total = await db.doctors.count_documents(query)
    skip = (page - 1) * limit
    
    cursor = db.doctors.find(query).sort("created_at", -1).skip(skip).limit(limit)
    doctors = await cursor.to_list(length=limit)
    
    items = []
    for doctor in doctors:
        doctor["id"] = str(doctor["_id"])
        items.append(DoctorRead(**doctor))
    
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        pages=calculate_pages(total, limit)
    )


@router.get("/{doctor_id}", response_model=DoctorRead)
async def get_doctor(
    doctor_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Get doctor by doctor_id"""
    doctor = await db.doctors.find_one({"doctor_id": doctor_id})
    
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Doctor with ID '{doctor_id}' not found"
        )
    
    doctor["id"] = str(doctor["_id"])
    return DoctorRead(**doctor)


@router.put("/{doctor_id}", response_model=DoctorRead)
async def update_doctor(
    doctor_id: str,
    doctor_data: DoctorUpdate,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Update doctor by doctor_id"""
    doctor = await db.doctors.find_one({"doctor_id": doctor_id})
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Doctor with ID '{doctor_id}' not found"
        )
    
    update_data = doctor_data.model_dump(exclude_unset=True)
    update_data["updated_at"] = datetime.utcnow()
    
    await db.doctors.update_one(
        {"doctor_id": doctor_id},
        {"$set": update_data}
    )
    
    updated_doctor = await db.doctors.find_one({"doctor_id": doctor_id})
    updated_doctor["id"] = str(updated_doctor["_id"])
    
    return DoctorRead(**updated_doctor)


@router.delete("/{doctor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_doctor(
    doctor_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Delete doctor by doctor_id"""
    result = await db.doctors.delete_one({"doctor_id": doctor_id})
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Doctor with ID '{doctor_id}' not found"
        )
    
    return None
