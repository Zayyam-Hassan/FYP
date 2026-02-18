"""
FastAPI application main entry point
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from app.core.config import settings
from app.core.db import connect_to_mongo, close_mongo_connection
from app.routers import (
    patients,
    doctors,
    medications,
    appointments,
    reports,
    ai_results
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown events"""
    # Startup
    await connect_to_mongo()
    
    # Load Inductive GraphSAGE Neo4j inference models on startup
    try:
        logger.info("Loading Inductive GraphSAGE Neo4j inference models...")
        import sys
        from pathlib import Path
        backend_dir = Path(__file__).parent.parent
        if str(backend_dir) not in sys.path:
            sys.path.insert(0, str(backend_dir))
        from ml_service.inference_graphsage_neo4j import get_graphsage_neo4j_inference_service
        ml_service = get_graphsage_neo4j_inference_service()
        if ml_service.is_loaded():
            logger.info(f"✓ Inductive GraphSAGE Neo4j models loaded successfully (service id: {id(ml_service)})")
        else:
            logger.warning("⚠ GraphSAGE Neo4j service created but models not loaded")
        try:
            from app.services.neo4j_sync import get_neo4j_sync_service
            sync_service = get_neo4j_sync_service()
            if sync_service:
                logger.info("✓ Neo4j sync service initialized")
            else:
                logger.warning("⚠ Neo4j sync service not available (check Neo4j configuration)")
        except Exception as sync_error:
            logger.warning(f"⚠ Neo4j sync service not available: {sync_error}")
    except Exception as e:
        logger.error(f"⚠ Failed to load GraphSAGE models: {e}", exc_info=True)
        logger.warning("API will continue without ML inference (will use fallback)")
    
    yield
    
    # Shutdown
    await close_mongo_connection()


# Create FastAPI app
app = FastAPI(
    title="HealthSage API",
    description="Backend API for HealthSage healthcare management system",
    version="1.0.0",
    lifespan=lifespan
)

# CORS - MUST BE FIRST, IMMEDIATELY AFTER APP CREATION
# Allow all origins for development (React Native Metro, Expo Go, etc.)
# Note: Using wildcard with credentials requires explicit origin list
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins - for development only
    allow_credentials=False,  # Must be False when using wildcard
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Normalize API prefix
API_PREFIX = settings.API_V1_PREFIX
if not API_PREFIX.startswith("/"):
    API_PREFIX = "/" + API_PREFIX
if API_PREFIX.endswith("/"):
    API_PREFIX = API_PREFIX[:-1]

# Include Routers (NO AUTH)
app.include_router(patients.router, prefix=API_PREFIX + "/patients", tags=["Patients"])
app.include_router(doctors.router, prefix=API_PREFIX + "/doctors", tags=["Doctors"])
app.include_router(medications.router, prefix=API_PREFIX + "/medications", tags=["Medications"])
app.include_router(appointments.router, prefix=API_PREFIX + "/appointments", tags=["Appointments"])
app.include_router(reports.router, prefix=API_PREFIX + "/reports", tags=["Reports"])
app.include_router(ai_results.router, prefix=API_PREFIX + "/ai", tags=["AI Results"])


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "HealthSage API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}
