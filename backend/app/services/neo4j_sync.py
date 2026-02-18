"""
MongoDB to Neo4j Synchronization Service

This service syncs patient data from MongoDB to Neo4j graph database.
It creates nodes and relationships in Neo4j based on MongoDB patient records.
"""

from typing import Dict, Any, Optional, List
from motor.motor_asyncio import AsyncIOMotorDatabase
from neo4j import GraphDatabase
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class Neo4jSyncService:
    """Service to sync MongoDB patient data to Neo4j graph database."""
    
    def __init__(
        self,
        neo4j_uri: str,
        neo4j_user: str,
        neo4j_password: str,
        neo4j_database: str = "neo4j"
    ):
        """
        Initialize Neo4j sync service.
        
        Args:
            neo4j_uri: Neo4j connection URI
            neo4j_user: Neo4j username
            neo4j_password: Neo4j password
            neo4j_database: Neo4j database name
        """
        self.driver = GraphDatabase.driver(
            neo4j_uri,
            auth=(neo4j_user, neo4j_password)
        )
        self.database = neo4j_database
        self._verify_connection()
    
    def _verify_connection(self):
        """Verify Neo4j connection."""
        try:
            with self.driver.session(database=self.database) as session:
                result = session.run("RETURN 1 as test")
                result.single()
            logger.info("✓ Neo4j connection verified")
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            raise ConnectionError(f"Failed to connect to Neo4j: {e}")
    
    def close(self):
        """Close Neo4j driver connection."""
        self.driver.close()
    
    def sync_patient_sync(
        self,
        patient_data: Dict[str, Any]
    ) -> bool:
        """
        Sync a single patient to Neo4j (synchronous version for use with async wrapper).
        
        Args:
            patient_data: Patient data dictionary from MongoDB
        
        Returns:
            True if successful, False otherwise
        """
        try:
            patient = patient_data
            if not patient:
                logger.warning(f"Patient data is empty")
                return False
            
            patient_id = patient.get("patient_id")
            if not patient_id:
                logger.warning(f"Patient data missing patient_id")
                return False
            
            # Sync to Neo4j
            with self.driver.session(database=self.database) as session:
                # Create or update patient node
                patient_query = """
                MERGE (p:ns0__Patient {ns0__patientID: $patient_id})
                SET p.ns0__hasRecordID = $patient_id,
                    p.updated_at = $updated_at
                RETURN id(p) as node_id
                """
                
                result = session.run(
                    patient_query,
                    {
                        "patient_id": patient_id,
                        "updated_at": datetime.utcnow().isoformat()
                    }
                )
                patient_node_id = result.single()["node_id"]
                
                # Create demographics node and relationship
                demographics = patient.get("demographics", {})
                if demographics:
                    demo_query = """
                    MATCH (p:ns0__Patient {ns0__patientID: $patient_id})
                    MERGE (d:Demographics {patient_id: $patient_id})
                    SET d.age = $age,
                        d.gender = $gender
                    MERGE (p)-[:hasDemographics]->(d)
                    """
                    
                    session.run(
                        demo_query,
                        {
                            "patient_id": patient_id,
                            "age": demographics.get("age", 0),
                            "gender": demographics.get("gender", "")
                        }
                    )
                
                # Create lab test nodes and relationships
                lab_tests = patient.get("lab_tests", {})
                if lab_tests:
                    lab_query = """
                    MATCH (p:ns0__Patient {ns0__patientID: $patient_id})
                    MERGE (l:LabTest {patient_id: $patient_id})
                    SET l.hba1c = $hba1c,
                        l.glucose = $glucose,
                        l.cholesterol = $cholesterol,
                        l.hdl = $hdl,
                        l.ldl = $ldl,
                        l.triglycerides = $triglycerides,
                        l.urea = $urea,
                        l.creatinine = $creatinine
                    MERGE (p)-[:hasLabTest]->(l)
                    """
                    
                    session.run(
                        lab_query,
                        {
                            "patient_id": patient_id,
                            "hba1c": lab_tests.get("hba1c") or 0,
                            "glucose": lab_tests.get("glucose") or 0,
                            "cholesterol": lab_tests.get("cholesterol") or 0,
                            "hdl": lab_tests.get("hdl") or 0,
                            "ldl": lab_tests.get("ldl") or 0,
                            "triglycerides": lab_tests.get("triglycerides") or 0,
                            "urea": lab_tests.get("urea") or 0,
                            "creatinine": lab_tests.get("creatinine") or 0
                        }
                    )
                
                # Create vital signs node and relationship
                vital_signs = patient.get("vital_signs", {})
                if vital_signs:
                    vital_query = """
                    MATCH (p:ns0__Patient {ns0__patientID: $patient_id})
                    MERGE (v:VitalSign {patient_id: $patient_id})
                    SET v.bmi = $bmi,
                        v.systolic_bp = $systolic_bp,
                        v.diastolic_bp = $diastolic_bp
                    MERGE (p)-[:hasVitalSign]->(v)
                    """
                    
                    session.run(
                        vital_query,
                        {
                            "patient_id": patient_id,
                            "bmi": vital_signs.get("bmi") or 0,
                            "systolic_bp": vital_signs.get("systolic_bp") or 0,
                            "diastolic_bp": vital_signs.get("diastolic_bp") or 0
                        }
                    )
                
                # Create condition nodes and relationships
                conditions = patient.get("conditions", [])
                if conditions:
                    for condition in conditions:
                        condition_query = """
                        MATCH (p:ns0__Patient {ns0__patientID: $patient_id})
                        MERGE (c:Resource {name: $condition})
                        SET c.type = 'Condition'
                        MERGE (p)-[:hasCondition]->(c)
                        """
                        
                        session.run(
                            condition_query,
                            {
                                "patient_id": patient_id,
                                "condition": condition
                            }
                        )
                
                # Create medication nodes and relationships (if medications exist)
                medications = patient.get("medications", [])
                if medications:
                    for med_id in medications:
                        med_query = """
                        MATCH (p:ns0__Patient {ns0__patientID: $patient_id})
                        MERGE (m:Medication {medication_id: $med_id})
                        MERGE (p)-[:hasMedication]->(m)
                        """
                        
                        session.run(
                            med_query,
                            {
                                "patient_id": patient_id,
                                "med_id": str(med_id)
                            }
                        )
                
                logger.info(f"✓ Synced patient {patient_id} to Neo4j")
                return True
        
        except Exception as e:
            logger.error(f"Error syncing patient to Neo4j: {e}")
            return False
    
    async def sync_patient(
        self,
        db: AsyncIOMotorDatabase,
        patient_id: str
    ) -> bool:
        """
        Sync a single patient from MongoDB to Neo4j (async wrapper).
        
        Args:
            db: MongoDB database instance
            patient_id: Patient ID to sync
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Fetch patient from MongoDB
            patient = await db.patients.find_one({"patient_id": patient_id})
            if not patient:
                logger.warning(f"Patient {patient_id} not found in MongoDB")
                return False
            
            # Call synchronous sync method
            return self.sync_patient_sync(patient)
        except Exception as e:
            logger.error(f"Error in async sync_patient: {e}")
            return False
    
    async def sync_all_patients(
        self,
        db: AsyncIOMotorDatabase,
        batch_size: int = 100
    ) -> Dict[str, int]:
        """
        Sync all patients from MongoDB to Neo4j.
        
        Args:
            db: MongoDB database instance
            batch_size: Number of patients to process in each batch
        
        Returns:
            Dictionary with sync statistics
        """
        stats = {"total": 0, "success": 0, "failed": 0}
        
        try:
            # Get all patient IDs
            cursor = db.patients.find({}, {"patient_id": 1})
            patient_ids = [doc["patient_id"] async for doc in cursor]
            stats["total"] = len(patient_ids)
            
            # Sync in batches
            for i in range(0, len(patient_ids), batch_size):
                batch = patient_ids[i:i + batch_size]
                for patient_id in batch:
                    if await self.sync_patient(db, patient_id):
                        stats["success"] += 1
                    else:
                        stats["failed"] += 1
                
                logger.info(f"Synced batch {i//batch_size + 1}: {stats['success']}/{stats['total']} patients")
        
        except Exception as e:
            logger.error(f"Error syncing all patients: {e}")
        
        return stats
    
    def delete_patient_sync(
        self,
        patient_id: str
    ) -> bool:
        """
        Delete a patient and all related nodes from Neo4j (synchronous).
        
        Args:
            patient_id: Patient ID to delete
        
        Returns:
            True if successful, False otherwise
        """
        try:
            with self.driver.session(database=self.database) as session:
                delete_query = """
                MATCH (p:ns0__Patient {ns0__patientID: $patient_id})
                DETACH DELETE p
                """
                
                session.run(delete_query, {"patient_id": patient_id})
                logger.info(f"✓ Deleted patient {patient_id} from Neo4j")
                return True
        
        except Exception as e:
            logger.error(f"Error deleting patient {patient_id} from Neo4j: {e}")
            return False
    
    async def delete_patient(
        self,
        patient_id: str
    ) -> bool:
        """
        Delete a patient and all related nodes from Neo4j (async wrapper).
        
        Args:
            patient_id: Patient ID to delete
        
        Returns:
            True if successful, False otherwise
        """
        # Run synchronous delete in thread pool
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.delete_patient_sync, patient_id)


def get_neo4j_sync_service() -> Optional[Neo4jSyncService]:
    """
    Get or create Neo4j sync service instance.
    
    Returns:
        Neo4jSyncService instance or None if configuration is missing
    """
    try:
        from app.core.config import settings
        
        return Neo4jSyncService(
            neo4j_uri=settings.NEO4J_URI,
            neo4j_user=settings.NEO4J_USER,
            neo4j_password=settings.NEO4J_PASSWORD,
            neo4j_database=settings.NEO4J_DATABASE
        )
    except Exception as e:
        logger.error(f"Failed to create Neo4j sync service: {e}")
        return None

