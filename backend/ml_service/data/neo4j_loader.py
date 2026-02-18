"""
Neo4j Data Loader for D-HealthSage
All data retrieval uses Cypher queries - NO RDF parsing allowed.

This module provides functions to:
- Fetch labeled patients
- Fetch patient subgraphs
- Fetch lifestyle events
- Fetch lab tests and vitals
- Fetch medication nodes
"""

from typing import List, Dict, Any, Optional, Tuple
from neo4j import GraphDatabase
import numpy as np
import warnings
from tqdm import tqdm


class Neo4jClient:
    """Neo4j client wrapper for D-HealthSage KG operations."""
    
    def __init__(self, uri: str, user: str, password: str, database: str = "neo4j"):
        """
        Initialize Neo4j connection.
        
        Args:
            uri: Neo4j connection URI (e.g., "bolt://localhost:7687")
            user: Neo4j username
            password: Neo4j password
            database: Database name (default: "neo4j")
        """
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.database = database
        self._verify_connection()
    
    def _verify_connection(self):
        """Verify Neo4j connection."""
        try:
            with self.driver.session(database=self.database) as session:
                result = session.run("RETURN 1 as test")
                result.single()
            print("✓ Neo4j connection verified")
        except Exception as e:
            raise ConnectionError(f"Failed to connect to Neo4j: {e}")
    
    def close(self):
        """Close Neo4j driver connection."""
        self.driver.close()
    
    def _run_query(self, query: str, parameters: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """Execute a Cypher query and return results."""
        # Suppress Neo4j deprecation warnings
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=UserWarning)
            with self.driver.session(database=self.database) as session:
                result = session.run(query, parameters or {})
                return [record.data() for record in result]
    
    def fetch_labeled_patients(self, label_property: str = "ns0__hasDiabetesClass") -> List[Dict[str, Any]]:
        """
        Fetch all patients with diabetes classification labels.
        
        Args:
            label_property: Property name containing the label (default: "ns0__hasDiabetesClass")
        
        Returns:
            List of patient records with their labels
        """
        # Use only ns0__ prefixed schema to avoid warnings
        query = f"""
        MATCH (p:ns0__Patient)
        WHERE p.ns0__hasDiabetesClass IS NOT NULL
        RETURN 
            id(p) as patient_id,
            p.ns0__patientID as patient_id_str,
            p.ns0__hasDiabetesClass as label,
            p.ns0__hasRecordID as record_id,
            labels(p) as node_labels
        """
        return self._run_query(query)
    
    def fetch_patient_neighbors(
        self, 
        patient_id: str, 
        depth: int = 1,
        relationship_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Fetch neighbors of a patient up to specified depth.
        
        Args:
            patient_id: Patient ID (string) or internal Neo4j ID (int)
            depth: Maximum depth to traverse (default: 1)
            relationship_types: Optional list of relationship types to filter
        
        Returns:
            List of neighbor nodes and relationships
        """
        if isinstance(patient_id, str):
            match_clause = """
            MATCH (p:ns0__Patient)
            WHERE p.ns0__patientID = $patient_id
            """
            params = {"patient_id": patient_id}
        else:
            match_clause = """
            MATCH (p:ns0__Patient)
            WHERE id(p) = $id
            """
            params = {"id": patient_id}
        
        rel_filter = ""
        if relationship_types:
            rel_types_str = "|".join(relationship_types)
            quoted_types = [f'"{rt}"' for rt in relationship_types]
            rel_filter = f"WHERE type(r) IN [{', '.join(quoted_types)}]"
        
        query = f"""
        {match_clause}
        MATCH path = (p)-[*1..{depth}]-(n)
        {rel_filter}
        UNWIND relationships(path) as r
        RETURN DISTINCT
            id(startNode(r)) as source_id,
            type(r) as rel_type,
            id(endNode(r)) as target_id,
            labels(startNode(r))[0] as source_label,
            labels(endNode(r))[0] as target_label,
            properties(startNode(r)) as source_props,
            properties(endNode(r)) as target_props,
            properties(r) as rel_props
        LIMIT 10000
        """
        
        return self._run_query(query, params)
    
    def fetch_full_patient_subgraph(
        self, 
        patient_id: str, 
        depth: int = 2
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Fetch complete patient subgraph including all connected nodes.
        
        Args:
            patient_id: Patient ID (string) or internal Neo4j ID (int)
            depth: Maximum depth to traverse (default: 2)
        
        Returns:
            Tuple of (nodes, relationships) as dictionaries
        """
        if isinstance(patient_id, str):
            # Use only ns0__patientID to avoid warnings
            match_clause = """
            MATCH (p)
            WHERE 'ns0__Patient' IN labels(p) AND p.ns0__patientID = $patient_id
            """
            params = {"patient_id": patient_id}
        else:
            match_clause = """
            MATCH (p)
            WHERE 'ns0__Patient' IN labels(p) AND id(p) = $id
            """
            params = {"id": patient_id}
        
        # Fetch all nodes in subgraph (using id() for compatibility)
        nodes_query = f"""
        {match_clause}
        MATCH path = (p)-[*0..{depth}]-(n)
        RETURN DISTINCT
            id(n) as node_id,
            labels(n) as labels,
            properties(n) as properties
        """
        
        # Fetch all relationships in subgraph
        rels_query = f"""
        {match_clause}
        MATCH path = (p)-[*1..{depth}]-(n)
        UNWIND relationships(path) as r
        RETURN DISTINCT
            id(startNode(r)) as source_id,
            type(r) as rel_type,
            id(endNode(r)) as target_id,
            properties(r) as rel_properties
        """
        
        nodes = self._run_query(nodes_query, params)
        relationships = self._run_query(rels_query, params)
        
        return nodes, relationships
    
    def fetch_batch_patient_subgraphs(
        self,
        patient_ids: List[str],
        depth: int = 2
    ) -> Dict[str, Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]]:
        """
        Fetch subgraphs for multiple patients in a single batch query.
        Much more efficient than individual queries.
        
        Args:
            patient_ids: List of patient ID strings
            depth: Maximum depth to traverse (default: 2)
        
        Returns:
            Dictionary mapping patient_id to (nodes, relationships) tuples
        """
        if not patient_ids:
            return {}
        
        # Batch query to fetch all patient subgraphs at once
        # First get all nodes
        nodes_query = f"""
        MATCH (p:ns0__Patient)
        WHERE p.ns0__patientID IN $patient_ids
        MATCH path = (p)-[*0..{depth}]-(n)
        WITH p.ns0__patientID as patient_id, 
             collect(DISTINCT {{node_id: id(n), labels: labels(n), properties: properties(n)}}) as nodes
        RETURN patient_id, nodes
        """
        
        # Then get all relationships
        rels_query = f"""
        MATCH (p:ns0__Patient)
        WHERE p.ns0__patientID IN $patient_ids
        MATCH path = (p)-[*1..{depth}]-(n)
        UNWIND relationships(path) as r
        WITH p.ns0__patientID as patient_id,
             id(startNode(r)) as source_id,
             type(r) as rel_type,
             id(endNode(r)) as target_id,
             properties(r) as rel_properties
        RETURN patient_id,
               collect(DISTINCT {{source_id: source_id, rel_type: rel_type, 
                                target_id: target_id, rel_properties: rel_properties}}) as rels
        """
        
        params = {"patient_ids": patient_ids}
        
        # Fetch nodes and relationships separately
        nodes_results = self._run_query(nodes_query, params)
        rels_results = self._run_query(rels_query, params)
        
        # Organize results by patient_id
        patient_subgraphs = {}
        
        # Process nodes
        for record in nodes_results:
            patient_id = record["patient_id"]
            nodes = record.get("nodes", [])
            patient_subgraphs[patient_id] = (nodes, [])
        
        # Process relationships
        for record in rels_results:
            patient_id = record["patient_id"]
            rels = record.get("rels", [])
            
            if patient_id in patient_subgraphs:
                # Deduplicate relationships
                seen_rels = set()
                unique_rels = []
                for rel in rels:
                    rel_key = (rel.get("source_id"), rel.get("rel_type"), rel.get("target_id"))
                    if rel_key not in seen_rels:
                        seen_rels.add(rel_key)
                        unique_rels.append(rel)
                
                nodes, _ = patient_subgraphs[patient_id]
                patient_subgraphs[patient_id] = (nodes, unique_rels)
        
        return patient_subgraphs
    
    def fetch_lifestyle_events(
        self, 
        patient_id: str,
        event_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Fetch lifestyle events for a patient.
        
        Args:
            patient_id: Patient ID (string) or internal Neo4j ID (int)
            event_types: Optional list of event types (e.g., ["SleepEvent", "MealEvent", "ActivityEvent"])
        
        Returns:
            List of lifestyle event records
        """
        if isinstance(patient_id, str):
            match_clause = """
            MATCH (p)
            WHERE 'ns0__Patient' IN labels(p) AND p.ns0__patientID = $patient_id
            """
            params = {"patient_id": patient_id}
        else:
            match_clause = """
            MATCH (p)
            WHERE 'ns0__Patient' IN labels(p) AND id(p) = $id
            """
            params = {"id": patient_id}
        
        type_filter = ""
        if event_types:
            quoted_types = [f'"{et}"' for et in event_types]
            type_filter = f"AND labels(e)[0] IN [{', '.join(quoted_types)}]"
        
        query = f"""
        {match_clause}
        MATCH (p)-[:hasLifestyleFactor|isLifestyleFactorOf*]-(e)
        WHERE 'LifestyleFactor' IN labels(e) OR 
              'SleepEvent' IN labels(e) OR 
              'MealEvent' IN labels(e) OR 
              'ActivityEvent' IN labels(e)
              {type_filter}
        RETURN 
            id(e) as event_id,
            labels(e) as event_labels,
            properties(e) as event_properties,
            id(p) as patient_id
        """
        
        return self._run_query(query, params)
    
    def fetch_labs(self, patient_id: str) -> List[Dict[str, Any]]:
        """
        Fetch lab test results for a patient.
        
        Args:
            patient_id: Patient ID (string) or internal Neo4j ID (int)
        
        Returns:
            List of lab test records
        """
        if isinstance(patient_id, str):
            match_clause = """
            MATCH (p)
            WHERE 'ns0__Patient' IN labels(p) AND p.ns0__patientID = $patient_id
            """
            params = {"patient_id": patient_id}
        else:
            match_clause = """
            MATCH (p)
            WHERE 'ns0__Patient' IN labels(p) AND id(p) = $id
            """
            params = {"id": patient_id}
        
        query = f"""
        {match_clause}
        MATCH (p)-[:hasLabTest]-(l:LabTest)
        RETURN 
            id(l) as lab_id,
            labels(l) as lab_labels,
            properties(l) as lab_properties,
            id(p) as patient_id
        """
        
        return self._run_query(query, params)
    
    def fetch_vitals(self, patient_id: str) -> List[Dict[str, Any]]:
        """
        Fetch vital signs for a patient.
        
        Args:
            patient_id: Patient ID (string) or internal Neo4j ID (int)
        
        Returns:
            List of vital sign records
        """
        if isinstance(patient_id, str):
            match_clause = """
            MATCH (p)
            WHERE 'ns0__Patient' IN labels(p) AND p.ns0__patientID = $patient_id
            """
            params = {"patient_id": patient_id}
        else:
            match_clause = """
            MATCH (p)
            WHERE 'ns0__Patient' IN labels(p) AND id(p) = $id
            """
            params = {"id": patient_id}
        
        query = f"""
        {match_clause}
        MATCH (p)-[:hasVitalSign]-(v:VitalSign)
        RETURN 
            id(v) as vital_id,
            labels(v) as vital_labels,
            properties(v) as vital_properties,
            id(p) as patient_id
        """
        
        return self._run_query(query, params)
    
    def fetch_medication_nodes(self) -> List[Dict[str, Any]]:
        """
        Fetch all medication nodes from Neo4j.
        
        Returns:
            List of medication records with all properties
        """
        query = """
        MATCH (m:Medication)
        RETURN 
            id(m) as medication_id,
            labels(m) as medication_labels,
            properties(m) as medication_properties
        """
        
        return self._run_query(query)
    
    def fetch_conditions(self, patient_id: str) -> List[Dict[str, Any]]:
        """
        Fetch conditions associated with a patient.
        
        Args:
            patient_id: Patient ID (string) or internal Neo4j ID (int)
        
        Returns:
            List of condition records
        """
        if isinstance(patient_id, str):
            match_clause = """
            MATCH (p)
            WHERE 'ns0__Patient' IN labels(p) AND p.ns0__patientID = $patient_id
            """
            params = {"patient_id": patient_id}
        else:
            match_clause = """
            MATCH (p)
            WHERE 'ns0__Patient' IN labels(p) AND id(p) = $id
            """
            params = {"id": patient_id}
        
        query = f"""
        {match_clause}
        MATCH (p)-[:hasCondition|diagnosedWith*]-(c:Condition)
        RETURN 
            id(c) as condition_id,
            labels(c) as condition_labels,
            properties(c) as condition_properties,
            id(p) as patient_id
        """
        
        return self._run_query(query, params)
    
    def get_all_triples(self, limit: Optional[int] = None) -> List[Tuple[int, str, int]]:
        """
        Export all triples from Neo4j as (head_id, relation_type, tail_id).
        
        Args:
            limit: Optional limit on number of triples
        
        Returns:
            List of (head_id, relation_type, tail_id) tuples
        """
        limit_clause = f"LIMIT {limit}" if limit else ""
        
        query = f"""
        MATCH (h)-[r]->(t)
        RETURN id(h) as head_id, type(r) as relation_type, id(t) as tail_id
        {limit_clause}
        """
        
        results = self._run_query(query)
        return [(r["head_id"], r["relation_type"], r["tail_id"]) for r in results]
    
    def get_entity_map(self) -> Dict[int, Dict[str, Any]]:
        """
        Create entity ID to label/properties mapping.
        
        Returns:
            Dictionary mapping node IDs to their labels and properties
        """
        query = """
        MATCH (n)
        RETURN id(n) as node_id, labels(n) as labels, properties(n) as properties
        """
        
        results = self._run_query(query)
        return {
            r["node_id"]: {
                "labels": r["labels"],
                "properties": r["properties"]
            }
            for r in results
        }
    
    def get_relation_map(self) -> Dict[str, int]:
        """
        Create relation type to index mapping.
        
        Returns:
            Dictionary mapping relation types to indices
        """
        query = """
        MATCH ()-[r]->()
        RETURN DISTINCT type(r) as rel_type
        ORDER BY rel_type
        """
        
        results = self._run_query(query)
        return {rel["rel_type"]: idx for idx, rel in enumerate(results)}
    
    def fetch_lifestyle_sequences(
        self,
        patient_id: str,
        event_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Fetch lifestyle events as time-ordered sequences for a patient.
        
        B4: Lifestyle Sequence Extraction
        Returns events ordered by timestamp for sequence modeling.
        
        Args:
            patient_id: Patient ID (string) or internal Neo4j ID (int)
            event_types: Optional list of event types to filter
        
        Returns:
            List of lifestyle event records ordered by timestamp
        """
        if isinstance(patient_id, str):
            # Try multiple patient ID property names for heterogeneous data
            match_clause = """
            MATCH (p)
            WHERE ('ns0__Patient' IN labels(p) OR 'Patient' IN labels(p))
              AND (p.ns0__patientID = $patient_id 
                   OR p.patientID = $patient_id 
                   OR p.patient_id = $patient_id
                   OR toString(p.No_Pation) = $patient_id
                   OR toString(p.ID) = $patient_id)
            """
            params = {"patient_id": str(patient_id)}
        else:
            match_clause = "MATCH (p) WHERE 'ns0__Patient' IN labels(p) OR 'Patient' IN labels(p)"
            params = {"id": patient_id}
        
        # Query based on reference pattern using OPTIONAL MATCH
        # Handles heterogeneous data with various relationship and property names
        query = f"""
        {match_clause}
        OPTIONAL MATCH (p)-[:ns0__hasActivityEvent|hasActivityEvent]->(ae)
        OPTIONAL MATCH (p)-[:ns0__hasMealEvent|hasMealEvent]->(me)
        OPTIONAL MATCH (p)-[:ns0__hasSleepEvent|hasSleepEvent]->(se)
        OPTIONAL MATCH (p)-[:ns0__hasGlucoseReading|hasGlucoseReading]->(gr)
        WITH p, 
             collect(DISTINCT CASE WHEN ae IS NOT NULL AND ('ActivityEvent' IN labels(ae) OR 'ns0__ActivityEvent' IN labels(ae)) THEN ae ELSE null END) as activities,
             collect(DISTINCT CASE WHEN me IS NOT NULL AND ('MealEvent' IN labels(me) OR 'ns0__MealEvent' IN labels(me)) THEN me ELSE null END) as meals,
             collect(DISTINCT CASE WHEN se IS NOT NULL AND ('SleepEvent' IN labels(se) OR 'ns0__SleepEvent' IN labels(se)) THEN se ELSE null END) as sleeps,
             collect(DISTINCT CASE WHEN gr IS NOT NULL AND ('GlucoseReading' IN labels(gr) OR 'ns0__GlucoseReading' IN labels(gr)) THEN gr ELSE null END) as glucose_readings
        UNWIND (activities + meals + sleeps + glucose_readings) as event
        WHERE event IS NOT NULL
        WITH event,
             CASE 
                 WHEN 'ActivityEvent' IN labels(event) OR 'ns0__ActivityEvent' IN labels(event) 
                 THEN 'ActivityEvent'
                 WHEN 'MealEvent' IN labels(event) OR 'ns0__MealEvent' IN labels(event) 
                 THEN 'MealEvent'
                 WHEN 'SleepEvent' IN labels(event) OR 'ns0__SleepEvent' IN labels(event) 
                 THEN 'SleepEvent'
                 WHEN 'GlucoseReading' IN labels(event) OR 'ns0__GlucoseReading' IN labels(event) 
                 THEN 'GlucoseReading'
                 ELSE null
             END as event_type,
             properties(event) as event_props
        WHERE event_type IS NOT NULL
        WITH event, event_type, event_props,
             COALESCE(
                 event.ns0__timestamp,
                 event.timestamp,
                 event.activity_ts,
                 event.meal_ts,
                 event.sleep_ts,
                 event.bg_ts,
                 event.ns0__activity_ts,
                 event.ns0__meal_ts,
                 event.ns0__sleep_ts,
                 event.ns0__bg_ts,
                 datetime()
             ) as timestamp
        RETURN 
            id(event) as event_id,
            event_type,
            timestamp,
            event_props as event_properties
        ORDER BY timestamp ASC
        """
        
        results = self._run_query(query, params)
        
        # Post-process to extract additional properties and handle missing timestamps
        for result in results:
            props = result.get('event_properties', {})
            
            # Extract timestamp from properties if not already set
            if result.get('timestamp') is None or result.get('timestamp') == '':
                timestamp = (props.get('ns0__timestamp') or 
                           props.get('timestamp') or 
                           props.get('activity_ts') or 
                           props.get('meal_ts') or 
                           props.get('sleep_ts') or
                           props.get('bg_ts') or
                           props.get('ns0__activity_ts') or
                           props.get('ns0__meal_ts') or
                           props.get('ns0__sleep_ts') or
                           props.get('ns0__bg_ts'))
                if timestamp:
                    result['timestamp'] = timestamp
        
        return results


# Convenience function for creating client from config
def create_neo4j_client(config: Dict[str, Any]) -> Neo4jClient:
    """
    Create Neo4jClient from configuration dictionary.
    
    Args:
        config: Dictionary with 'uri', 'user', 'password', and optionally 'database'
    
    Returns:
        Neo4jClient instance
    """
    return Neo4jClient(
        uri=config["uri"],
        user=config["user"],
        password=config.get("password", ""),
        database=config.get("database", "neo4j")
    )

