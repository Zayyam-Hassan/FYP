"""
Appointment routes - NO AUTHENTICATION
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from app.core.db import get_database
from app.schemas.appointment import AppointmentCreate, AppointmentUpdate, AppointmentRead
from app.utils.pagination import PaginatedResponse, calculate_pages

router = APIRouter(tags=["appointments"])


@router.post("", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED)
async def create_appointment(
    appointment_data: AppointmentCreate,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Create a new appointment"""
    # Verify patient exists
    patient = await db.patients.find_one({"patient_id": appointment_data.patient_id})
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{appointment_data.patient_id}' not found"
        )
    
    # Verify doctor exists
    doctor = await db.doctors.find_one({"doctor_id": appointment_data.doctor_id})
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Doctor with ID '{appointment_data.doctor_id}' not found"
        )
    
    # Create appointment document
    appointment_doc = appointment_data.model_dump()
    appointment_doc["created_at"] = datetime.utcnow()
    appointment_doc["updated_at"] = datetime.utcnow()
    
    result = await db.appointments.insert_one(appointment_doc)
    appointment_doc["_id"] = result.inserted_id
    appointment_doc["id"] = str(result.inserted_id)
    
    return AppointmentRead(**appointment_doc)


@router.get("", response_model=PaginatedResponse[AppointmentRead])
async def list_appointments(
    patient_id: Optional[str] = Query(None, description="Filter by patient_id"),
    doctor_id: Optional[str] = Query(None, description="Filter by doctor_id"),
    status: Optional[str] = Query(None, description="Filter by status"),
    start_date: Optional[datetime] = Query(None, description="Filter appointments from this date"),
    end_date: Optional[datetime] = Query(None, description="Filter appointments until this date"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """List appointments with filters and pagination"""
    query = {}
    
    if patient_id:
        query["patient_id"] = patient_id
    if doctor_id:
        query["doctor_id"] = doctor_id
    if status:
        query["status"] = status
    if start_date or end_date:
        query["scheduled_at"] = {}
        if start_date:
            query["scheduled_at"]["$gte"] = start_date
        if end_date:
            query["scheduled_at"]["$lte"] = end_date
    
    total = await db.appointments.count_documents(query)
    skip = (page - 1) * limit
    
    cursor = db.appointments.find(query).sort("scheduled_at", 1).skip(skip).limit(limit)
    appointments = await cursor.to_list(length=limit)
    
    items = []
    for appointment in appointments:
        appointment["id"] = str(appointment["_id"])
        items.append(AppointmentRead(**appointment))
    
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        pages=calculate_pages(total, limit)
    )


@router.get("/{appointment_id}", response_model=AppointmentRead)
async def get_appointment(
    appointment_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Get appointment by appointment_id"""
    try:
        appointment = await db.appointments.find_one({"_id": ObjectId(appointment_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid appointment ID format"
        )
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Appointment with ID '{appointment_id}' not found"
        )
    
    appointment["id"] = str(appointment["_id"])
    return AppointmentRead(**appointment)


@router.put("/{appointment_id}", response_model=AppointmentRead)
async def update_appointment(
    appointment_id: str,
    appointment_data: AppointmentUpdate,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Update appointment by appointment_id"""
    try:
        appointment = await db.appointments.find_one({"_id": ObjectId(appointment_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid appointment ID format"
        )
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Appointment with ID '{appointment_id}' not found"
        )
    
    update_data = appointment_data.model_dump(exclude_unset=True)
    update_data["updated_at"] = datetime.utcnow()
    
    await db.appointments.update_one(
        {"_id": ObjectId(appointment_id)},
        {"$set": update_data}
    )
    
    updated_appointment = await db.appointments.find_one({"_id": ObjectId(appointment_id)})
    updated_appointment["id"] = str(updated_appointment["_id"])
    
    return AppointmentRead(**updated_appointment)


@router.delete("/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_appointment(
    appointment_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Delete appointment by appointment_id"""
    try:
        result = await db.appointments.delete_one({"_id": ObjectId(appointment_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid appointment ID format"
        )
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Appointment with ID '{appointment_id}' not found"
        )
    
    return None
