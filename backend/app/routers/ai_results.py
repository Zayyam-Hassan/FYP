"""
AI Results routes - NO AUTHENTICATION
Endpoints: POST /api/v1/ai/predict-risk, GET /api/v1/ai/compatibility/{patient_id}/{medication_id}
"""
from datetime import datetime
from typing import Optional
import random
import logging
from fastapi import APIRouter, Depends, HTTPException, status, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from app.core.db import get_database
from app.schemas.ai_result import (
    AIResultRead,
    RiskPredictionRequest,
    RiskPredictionResponse,
    CompatibilityResponse
)
from app.utils.pagination import PaginatedResponse, calculate_pages

logger = logging.getLogger(__name__)
router = APIRouter(tags=["ai-results"])


def get_ml_service():
    """Get GraphSAGE Neo4j inference service (lazy import to avoid startup errors)."""
    try:
        import sys
        from pathlib import Path
        backend_dir = Path(__file__).parent.parent.parent
        if str(backend_dir) not in sys.path:
            sys.path.insert(0, str(backend_dir))
        from ml_service.inference_graphsage_neo4j import get_graphsage_neo4j_inference_service
        service = get_graphsage_neo4j_inference_service()
        is_loaded = service.is_loaded() if service else False
        has_model = service._model is not None if service else None
        has_scaler = service._scaler is not None if service else None
        service_id = id(service) if service else None
        print(f"[ROUTER] GraphSAGE Neo4j service retrieved: id={service_id}, is_loaded={is_loaded}, model={has_model}, scaler={has_scaler}")
        logger.info(f"GraphSAGE Neo4j service retrieved: id={service_id}, is_loaded={is_loaded}, model={has_model}, scaler={has_scaler}")
        return service
    except Exception as e:
        print(f"[ROUTER] ERROR: Failed to import GraphSAGE Neo4j service: {e}")
        import traceback
        traceback.print_exc()
        logger.error(f"Failed to import GraphSAGE Neo4j service: {e}", exc_info=True)
        return None


@router.get("", response_model=PaginatedResponse[AIResultRead])
async def list_ai_results(
    patient_id: Optional[str] = Query(None, description="Filter by patient_id"),
    type: Optional[str] = Query(None, description="Filter by result type"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """List AI results with filters and pagination"""
    query = {}
    
    if patient_id:
        query["patient_id"] = patient_id
    if type:
        query["type"] = type
    
    total = await db.ai_results.count_documents(query)
    skip = (page - 1) * limit
    
    cursor = db.ai_results.find(query).sort("created_at", -1).skip(skip).limit(limit)
    results = await cursor.to_list(length=limit)
    
    items = []
    for result in results:
        result["id"] = str(result["_id"])
        items.append(AIResultRead(**result))
    
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        pages=calculate_pages(total, limit)
    )


@router.get("/{result_id}", response_model=AIResultRead)
async def get_ai_result(
    result_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Get AI result by result_id"""
    try:
        result = await db.ai_results.find_one({"_id": ObjectId(result_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid result ID format"
        )
    
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"AI result with ID '{result_id}' not found"
        )
    
    result["id"] = str(result["_id"])
    return AIResultRead(**result)


@router.post("/predict-risk", response_model=RiskPredictionResponse)
async def predict_risk(
    request: RiskPredictionRequest,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """
    Predict patient risk using ML inference
    POST /api/v1/ai/predict-risk
    """
    # Verify patient exists
    patient = await db.patients.find_one({"patient_id": request.patient_id})
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{request.patient_id}' not found"
        )
    
    # Get GraphSAGE Neo4j inference service
    print(f"[PREDICT-RISK] Getting GraphSAGE Neo4j service for patient {request.patient_id}")
    ml_service = get_ml_service()
    
    if ml_service is None:
        print(f"[PREDICT-RISK] GraphSAGE Neo4j service is None, using fallback")
        logger.warning(f"GraphSAGE Neo4j service is None, using fallback prediction for patient {request.patient_id}")
    elif not ml_service.is_loaded():
        print(f"[PREDICT-RISK] GraphSAGE Neo4j service exists but not loaded, using fallback")
        logger.warning(f"GraphSAGE Neo4j service not loaded, using fallback for patient {request.patient_id}")
    else:
        print(f"[PREDICT-RISK] GraphSAGE Neo4j service is loaded and ready, using real ML inference")
        logger.info(f"GraphSAGE Neo4j service is loaded and ready for patient {request.patient_id}")
    
    if ml_service is None or not ml_service.is_loaded():
        # Fallback to mock prediction
        risk_score = round(random.uniform(0.0, 1.0), 2)
        if risk_score < 0.4:
            risk_class = "low"
        elif risk_score < 0.7:
            risk_class = "medium"
        else:
            risk_class = "high"
        confidence = round(random.uniform(0.75, 0.95), 2)
        factors = {
            "clinical": patient.get("conditions", []),
            "lifestyle": ["Sedentary lifestyle", "Poor diet"],
            "genetic": ["Family history"]
        }
        recommendations = [
            "Maintain regular exercise routine",
            "Follow a balanced diet",
            "Monitor blood glucose levels regularly",
            "Attend regular check-ups"
        ]
        clinical_summary = f"Patient shows {risk_class} risk indicators. {'Immediate attention recommended.' if risk_class == 'high' else 'Continue monitoring.'}"
        model_version = "fallback_v1.0"
    else:
        try:
            logger.info(f"Running GraphSAGE inference for patient {request.patient_id} (fetching from Neo4j)")
            result = ml_service.predict_risk(request.patient_id, depth=2, patient_data_from_mongo=patient)
            risk_score = result["risk_score"]
            risk_class = result["risk_class"]
            confidence = result["confidence"]
            factors = result["factors"]
            recommendations = result["recommendations"]
            clinical_summary = result["clinical_summary"]
            model_version = "graphsage_inductive_v1.0"
        except Exception as e:
            logger.error(f"GraphSAGE inference failed for patient {request.patient_id}: {e}")
            # Fallback to mock
            risk_score = round(random.uniform(0.0, 1.0), 2)
            if risk_score < 0.4:
                risk_class = "low"
            elif risk_score < 0.7:
                risk_class = "medium"
            else:
                risk_class = "high"
            confidence = round(random.uniform(0.75, 0.95), 2)
            factors = {
                "clinical": patient.get("conditions", []),
                "lifestyle": ["Sedentary lifestyle", "Poor diet"],
                "genetic": ["Family history"]
            }
            recommendations = [
                "Maintain regular exercise routine",
                "Follow a balanced diet",
                "Monitor blood glucose levels regularly",
                "Attend regular check-ups"
            ]
            clinical_summary = f"Patient shows {risk_class} risk indicators. {'Immediate attention recommended.' if risk_class == 'high' else 'Continue monitoring.'}"
            model_version = "fallback_v1.0"
    
    # Store in ai_results
    ai_result_doc = {
        "patient_id": request.patient_id,
        "type": "risk_prediction",
        "input": {"patient_id": request.patient_id},
        "output": {
            "risk_score": risk_score,
            "risk_class": risk_class,
            "confidence": confidence,
            "factors": factors,
            "recommendations": recommendations,
            "clinical_summary": clinical_summary
        },
        "model_version": model_version,
        "created_at": datetime.utcnow()
    }
    
    await db.ai_results.insert_one(ai_result_doc)
    
    return RiskPredictionResponse(
        patient_id=request.patient_id,
        risk_score=risk_score,
        risk_class=risk_class,
        confidence=confidence,
        factors=factors,
        recommendations=recommendations,
        clinical_summary=clinical_summary,
        model_version=model_version
    )


@router.get("/compatibility/{patient_id}/{medication_id}", response_model=CompatibilityResponse)
async def check_medication_compatibility(
    patient_id: str,
    medication_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """
    Check medication compatibility (stub endpoint for future ML integration)
    GET /api/v1/ai/compatibility/{patient_id}/{medication_id}
    """
    # Verify patient exists
    patient = await db.patients.find_one({"patient_id": patient_id})
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{patient_id}' not found"
        )
    
    # Verify medication exists
    medication = await db.medications.find_one({"medication_id": medication_id})
    if not medication:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medication with ID '{medication_id}' not found"
        )
    
    # Generate mock compatibility score (-1 to 1)
    compatibility_score = round(random.uniform(-1.0, 1.0), 2)
    
    if compatibility_score > 0.5:
        summary = f"The medication {medication['name']} appears to be compatible with the patient. However, always consult with a healthcare provider."
        contraindications = []
        interactions = []
    elif compatibility_score > -0.5:
        summary = f"Caution is advised when prescribing {medication['name']}. Some interactions may apply."
        contraindications = []
        interactions = medication.get("warnings", [])[:2] if isinstance(medication.get("warnings"), list) else []
    else:
        summary = f"Strong caution: {medication['name']} may not be recommended due to potential contraindications."
        contraindications = medication.get("warnings", [])[:2] if isinstance(medication.get("warnings"), list) else []
        interactions = ["Potential interaction with patient conditions"]
    
    # Store in ai_results
    ai_result_doc = {
        "patient_id": patient_id,
        "type": "medication_compatibility",
        "input": {
            "patient_id": patient_id,
            "medication_id": medication_id
        },
        "output": {
            "compatibility_score": compatibility_score,
            "summary": summary,
            "contraindications": contraindications,
            "interactions": interactions
        },
        "model_version": "mock_v1.0",
        "created_at": datetime.utcnow()
    }
    
    await db.ai_results.insert_one(ai_result_doc)
    
    return CompatibilityResponse(
        patient_id=patient_id,
        medication_id=medication_id,
        compatibility_score=compatibility_score,
        summary=summary,
        contraindications=contraindications,
        interactions=interactions
    )
