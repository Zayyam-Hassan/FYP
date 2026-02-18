"""
Report routes - NO AUTHENTICATION
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from app.core.db import get_database
from app.schemas.report import ReportCreate, ReportUpdate, ReportRead
from app.utils.pagination import PaginatedResponse, calculate_pages

router = APIRouter(tags=["reports"])


@router.post("", response_model=ReportRead, status_code=status.HTTP_201_CREATED)
async def create_report(
    report_data: ReportCreate,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Create a new report"""
    # Verify patient exists
    patient = await db.patients.find_one({"patient_id": report_data.patient_id})
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{report_data.patient_id}' not found"
        )
    
    # Create report document
    report_doc = report_data.model_dump()
    report_doc["generated_at"] = datetime.utcnow()
    report_doc["created_at"] = datetime.utcnow()
    report_doc["updated_at"] = datetime.utcnow()
    
    result = await db.reports.insert_one(report_doc)
    report_doc["_id"] = result.inserted_id
    report_doc["id"] = str(result.inserted_id)
    
    return ReportRead(**report_doc)


@router.get("", response_model=PaginatedResponse[ReportRead])
async def list_reports(
    patient_id: Optional[str] = Query(None, description="Filter by patient_id"),
    type: Optional[str] = Query(None, description="Filter by report type"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """List reports with filters and pagination"""
    query = {}
    
    if patient_id:
        query["patient_id"] = patient_id
    if type:
        query["type"] = type
    
    total = await db.reports.count_documents(query)
    skip = (page - 1) * limit
    
    cursor = db.reports.find(query).sort("generated_at", -1).skip(skip).limit(limit)
    reports = await cursor.to_list(length=limit)
    
    items = []
    for report in reports:
        report["id"] = str(report["_id"])
        if report.get("generated_by"):
            report["generated_by"] = str(report["generated_by"])
        items.append(ReportRead(**report))
    
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        pages=calculate_pages(total, limit)
    )


@router.get("/{report_id}", response_model=ReportRead)
async def get_report(
    report_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Get report by report_id"""
    try:
        report = await db.reports.find_one({"_id": ObjectId(report_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid report ID format"
        )
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report with ID '{report_id}' not found"
        )
    
    report["id"] = str(report["_id"])
    if report.get("generated_by"):
        report["generated_by"] = str(report["generated_by"])
    
    return ReportRead(**report)


@router.put("/{report_id}", response_model=ReportRead)
async def update_report(
    report_id: str,
    report_data: ReportUpdate,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Update report by report_id"""
    try:
        report = await db.reports.find_one({"_id": ObjectId(report_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid report ID format"
        )
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report with ID '{report_id}' not found"
        )
    
    update_data = report_data.model_dump(exclude_unset=True)
    update_data["updated_at"] = datetime.utcnow()
    
    await db.reports.update_one(
        {"_id": ObjectId(report_id)},
        {"$set": update_data}
    )
    
    updated_report = await db.reports.find_one({"_id": ObjectId(report_id)})
    updated_report["id"] = str(updated_report["_id"])
    if updated_report.get("generated_by"):
        updated_report["generated_by"] = str(updated_report["generated_by"])
    
    return ReportRead(**updated_report)


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    report_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Delete report by report_id"""
    try:
        result = await db.reports.delete_one({"_id": ObjectId(report_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid report ID format"
        )
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report with ID '{report_id}' not found"
        )
    
    return None
