"""
Patient routes - NO AUTHENTICATION
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from app.core.db import get_database
from app.schemas.patient import PatientCreate, PatientUpdate, PatientRead, PatientListItem
from app.utils.pagination import PaginatedResponse, calculate_pages
from app.utils.validators import check_unique_field

router = APIRouter(tags=["patients"])


@router.post("", response_model=PatientRead, status_code=status.HTTP_201_CREATED)
async def create_patient(
    patient_data: PatientCreate,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Create a new patient"""
    # Check if patient_id is unique
    if not await check_unique_field(db, "patients", "patient_id", patient_data.patient_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Patient with ID '{patient_data.patient_id}' already exists"
        )
    
    # Create patient document
    patient_doc = patient_data.model_dump()
    patient_doc["created_at"] = datetime.utcnow()
    patient_doc["updated_at"] = datetime.utcnow()
    
    result = await db.patients.insert_one(patient_doc)
    patient_doc["_id"] = result.inserted_id
    patient_doc["id"] = str(result.inserted_id)
    
    # Sync to Neo4j (async, non-blocking)
    try:
        from app.services.neo4j_sync import get_neo4j_sync_service
        sync_service = get_neo4j_sync_service()
        if sync_service:
            # Run sync in background (don't await to avoid blocking)
            import asyncio
            asyncio.create_task(sync_service.sync_patient(db, patient_data.patient_id))
    except Exception as e:
        # Log error but don't fail the request
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Failed to sync patient {patient_data.patient_id} to Neo4j: {e}")
    
    return PatientRead(**patient_doc)


@router.get("", response_model=PaginatedResponse[PatientListItem])
async def list_patients(
    search: Optional[str] = Query(None, description="Search by patient_id"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Items per page"),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """List patients with pagination and search"""
    # Build query
    query = {}
    if search:
        query["patient_id"] = {"$regex": search, "$options": "i"}
    
    # Count total
    total = await db.patients.count_documents(query)
    
    # Calculate skip
    skip = (page - 1) * limit
    
    # Fetch patients
    cursor = db.patients.find(query).sort("created_at", -1).skip(skip).limit(limit)
    patients = await cursor.to_list(length=limit)
    
    # Convert to response format
    items = []
    for patient in patients:
        patient["id"] = str(patient["_id"])
        items.append(PatientListItem(**patient))
    
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        pages=calculate_pages(total, limit)
    )


@router.get("/{patient_id}", response_model=PatientRead)
async def get_patient(
    patient_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Get patient by patient_id"""
    patient = await db.patients.find_one({"patient_id": patient_id})
    
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{patient_id}' not found"
        )
    
    patient["id"] = str(patient["_id"])
    return PatientRead(**patient)


@router.put("/{patient_id}", response_model=PatientRead)
async def update_patient(
    patient_id: str,
    patient_data: PatientUpdate,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Update patient by patient_id"""
    # Find patient
    patient = await db.patients.find_one({"patient_id": patient_id})
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{patient_id}' not found"
        )
    
    # Prepare update data
    update_data = patient_data.model_dump(exclude_unset=True)
    update_data["updated_at"] = datetime.utcnow()
    
    # Update patient
    await db.patients.update_one(
        {"patient_id": patient_id},
        {"$set": update_data}
    )
    
    # Sync to Neo4j (async, non-blocking)
    try:
        from app.services.neo4j_sync import get_neo4j_sync_service
        sync_service = get_neo4j_sync_service()
        if sync_service:
            # Run sync in background (don't await to avoid blocking)
            import asyncio
            asyncio.create_task(sync_service.sync_patient(db, patient_id))
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Failed to sync patient {patient_id} to Neo4j: {e}")
    
    # Fetch updated patient
    updated_patient = await db.patients.find_one({"patient_id": patient_id})
    updated_patient["id"] = str(updated_patient["_id"])
    
    return PatientRead(**updated_patient)


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_patient(
    patient_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Delete patient by patient_id"""
    result = await db.patients.delete_one({"patient_id": patient_id})
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{patient_id}' not found"
        )
    
    # Delete from Neo4j (async, non-blocking)
    try:
        from app.services.neo4j_sync import get_neo4j_sync_service
        sync_service = get_neo4j_sync_service()
        if sync_service:
            # Run delete in background (don't await to avoid blocking)
            import asyncio
            asyncio.create_task(sync_service.delete_patient(patient_id))
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Failed to delete patient {patient_id} from Neo4j: {e}")
    
    return None
