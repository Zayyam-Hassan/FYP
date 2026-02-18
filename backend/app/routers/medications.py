"""
Medication routes - NO AUTHENTICATION
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.core.db import get_database
from app.schemas.medication import MedicationCreate, MedicationUpdate, MedicationRead
from app.utils.pagination import PaginatedResponse, calculate_pages
from app.utils.validators import check_unique_field

router = APIRouter(tags=["medications"])


@router.post("", response_model=MedicationRead, status_code=status.HTTP_201_CREATED)
async def create_medication(
    medication_data: MedicationCreate,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Create a new medication"""
    # Check if medication_id is unique
    if not await check_unique_field(db, "medications", "medication_id", medication_data.medication_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Medication with ID '{medication_data.medication_id}' already exists"
        )
    
    # Create medication document
    medication_doc = medication_data.model_dump()
    medication_doc["created_at"] = datetime.utcnow()
    medication_doc["updated_at"] = datetime.utcnow()
    
    result = await db.medications.insert_one(medication_doc)
    medication_doc["_id"] = result.inserted_id
    medication_doc["id"] = str(result.inserted_id)
    
    return MedicationRead(**medication_doc)


@router.get("", response_model=PaginatedResponse[MedicationRead])
async def list_medications(
    search: Optional[str] = Query(None, description="Search by name or brand"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """List medications with pagination and search"""
    query = {}
    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"brand_name": {"$regex": search, "$options": "i"}}
        ]
    
    total = await db.medications.count_documents(query)
    skip = (page - 1) * limit
    
    cursor = db.medications.find(query).sort("name", 1).skip(skip).limit(limit)
    medications = await cursor.to_list(length=limit)
    
    items = []
    for medication in medications:
        medication["id"] = str(medication["_id"])
        items.append(MedicationRead(**medication))
    
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        pages=calculate_pages(total, limit)
    )


@router.get("/{medication_id}", response_model=MedicationRead)
async def get_medication(
    medication_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Get medication by medication_id"""
    medication = await db.medications.find_one({"medication_id": medication_id})
    
    if not medication:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medication with ID '{medication_id}' not found"
        )
    
    medication["id"] = str(medication["_id"])
    return MedicationRead(**medication)


@router.put("/{medication_id}", response_model=MedicationRead)
async def update_medication(
    medication_id: str,
    medication_data: MedicationUpdate,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Update medication by medication_id"""
    medication = await db.medications.find_one({"medication_id": medication_id})
    if not medication:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medication with ID '{medication_id}' not found"
        )
    
    update_data = medication_data.model_dump(exclude_unset=True)
    update_data["updated_at"] = datetime.utcnow()
    
    await db.medications.update_one(
        {"medication_id": medication_id},
        {"$set": update_data}
    )
    
    updated_medication = await db.medications.find_one({"medication_id": medication_id})
    updated_medication["id"] = str(updated_medication["_id"])
    
    return MedicationRead(**updated_medication)
