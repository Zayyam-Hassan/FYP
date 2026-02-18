"""
Background sync job for MongoDB to Neo4j synchronization.

This can be run as a separate process or scheduled task.
"""

import asyncio
import logging
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient
from app.core.config import settings
from app.services.neo4j_sync import Neo4jSyncService, get_neo4j_sync_service
from app.core.db import get_database

logger = logging.getLogger(__name__)


async def sync_all_patients_to_neo4j():
    """
    Sync all patients from MongoDB to Neo4j.
    This can be called as a background job.
    """
    try:
        # Connect to MongoDB
        client = AsyncIOMotorClient(settings.MONGODB_URI)
        db = client[settings.MONGODB_DB_NAME]
        
        # Get Neo4j sync service
        sync_service = get_neo4j_sync_service()
        if not sync_service:
            logger.error("Neo4j sync service not available")
            return
        
        # Sync all patients
        logger.info("Starting full patient sync to Neo4j...")
        stats = await sync_service.sync_all_patients(db)
        
        logger.info(f"Sync complete: {stats['success']}/{stats['total']} patients synced successfully")
        if stats['failed'] > 0:
            logger.warning(f"{stats['failed']} patients failed to sync")
        
        # Close connections
        sync_service.close()
        client.close()
    
    except Exception as e:
        logger.error(f"Error during background sync: {e}", exc_info=True)


async def sync_patient_to_neo4j(patient_id: str):
    """
    Sync a single patient from MongoDB to Neo4j.
    
    Args:
        patient_id: Patient ID to sync
    """
    try:
        # Connect to MongoDB
        client = AsyncIOMotorClient(settings.MONGODB_URI)
        db = client[settings.MONGODB_DB_NAME]
        
        # Get Neo4j sync service
        sync_service = get_neo4j_sync_service()
        if not sync_service:
            logger.error("Neo4j sync service not available")
            return False
        
        # Sync patient
        success = await sync_service.sync_patient(db, patient_id)
        
        # Close connections
        sync_service.close()
        client.close()
        
        return success
    
    except Exception as e:
        logger.error(f"Error syncing patient {patient_id}: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    # Run as standalone script
    logging.basicConfig(level=logging.INFO)
    asyncio.run(sync_all_patients_to_neo4j())


