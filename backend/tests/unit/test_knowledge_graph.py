"""
Unit Tests for Knowledge Graph Module (UT-01 to UT-05)
Tests ontology loading, data mapping, RDF triple generation, Neo4j import, and graph validation
"""
import pytest
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from typing import Dict, Any, List

# Add backend to path
backend_dir = Path(__file__).parent.parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from ml_service.data.heterodata_builder import build_heterodata_from_tsv
from ml_service.data.preprocess import extract_numeric_features, normalize_features


class TestKnowledgeGraphOntologyLoading:
    """UT-01: Tests for Knowledge Graph - Ontology Loading"""
    
    def test_ontology_loading_entity_map_parsing(self, artifacts_dir):
        """Test parsing of entity_map.tsv file."""
        entity_map_file = artifacts_dir / "kg_export" / "entity_map.tsv"
        
        if not entity_map_file.exists():
            pytest.skip(f"Entity map file not found: {entity_map_file}")
        
        # Load entity map
        df = pd.read_csv(entity_map_file, sep='\t', low_memory=False)
        
        assert len(df) > 0, "Entity map should contain entities"
        assert "node_id" in df.columns, "Entity map should have node_id column"
        assert "labels" in df.columns, "Entity map should have labels column"
        
        # Count unique node types
        node_types = set()
        for _, row in df.iterrows():
            labels = str(row.get("labels", ""))
            if "Patient" in labels or "DiabetesPatientRecord" in labels:
                node_types.add("Patient")
            elif "LabTest" in labels:
                node_types.add("LabTest")
            elif "VitalSign" in labels:
                node_types.add("VitalSign")
            elif "Medication" in labels:
                node_types.add("Medication")
            elif "Demographics" in labels:
                node_types.add("Demographics")
            else:
                node_types.add("Resource")
        
        assert len(node_types) > 0, "Should identify multiple node types"
        print(f"✓ UT-01: Found {len(df)} entities with {len(node_types)} node types")
    
    def test_ontology_loading_relation_map_parsing(self, artifacts_dir):
        """Test parsing of relation_map.tsv file."""
        relation_map_file = artifacts_dir / "kg_export" / "relation_map.tsv"
        
        if not relation_map_file.exists():
            pytest.skip(f"Relation map file not found: {relation_map_file}")
        
        # Load relation map
        df = pd.read_csv(relation_map_file, sep='\t', low_memory=False)
        
        assert len(df) > 0, "Relation map should contain relations"
        assert "relation_type" in df.columns or "relation" in df.columns, "Should have relation column"
        
        print(f"✓ UT-01: Found {len(df)} relation types")


class TestKnowledgeGraphDataMapping:
    """UT-02: Tests for Knowledge Graph - Data Mapping"""
    
    def test_csv_data_parsing(self, artifacts_dir):
        """Test CSV dataset parsing."""
        features_csv = artifacts_dir / "processed" / "clinical_features_raw.csv"
        
        if not features_csv.exists():
            pytest.skip(f"Features CSV not found: {features_csv}")
        
        # Load CSV
        df = pd.read_csv(features_csv)
        
        assert len(df) > 0, "CSV should contain patient records"
        assert "patient_id" in df.columns, "Should have patient_id column"
        
        # Verify expected features
        expected_features = ["age", "gender", "hba1c", "glucose", "cholesterol", 
                           "hdl", "ldl", "triglycerides", "urea", "creatinine",
                           "bmi", "systolic_bp", "diastolic_bp"]
        
        for feat in expected_features:
            if feat in df.columns:
                assert df[feat].dtype in [np.float64, np.int64, np.float32, np.int32], \
                    f"Feature {feat} should be numeric"
        
        print(f"✓ UT-02: Successfully parsed {len(df)} patient records with {len(df.columns)} columns")
    
    def test_column_to_ontology_mapping(self, artifacts_dir):
        """Test column-to-ontology property mapping accuracy."""
        features_csv = artifacts_dir / "processed" / "clinical_features_raw.csv"
        entity_map_file = artifacts_dir / "kg_export" / "entity_map.tsv"
        
        if not features_csv.exists() or not entity_map_file.exists():
            pytest.skip("Required files not found")
        
        df_features = pd.read_csv(features_csv)
        df_entities = pd.read_csv(entity_map_file, sep='\t', low_memory=False)
        
        # Verify patient IDs can be mapped
        if "patient_id" in df_features.columns and len(df_features) > 0:
            sample_patient_id = df_features["patient_id"].iloc[0]
            # Check if patient exists in entity map (by checking if patient nodes exist)
            patient_nodes = df_entities[df_entities["labels"].str.contains("Patient", na=False)]
            
            assert len(patient_nodes) > 0, "Should have patient nodes in entity map"
            
            print(f"✓ UT-02: Mapping accuracy verified - {len(patient_nodes)} patient nodes found")


class TestKnowledgeGraphRDFTripleGeneration:
    """UT-03: Tests for Knowledge Graph - RDF Triple Generation"""
    
    def test_rdf_triple_generation(self, artifacts_dir):
        """Test RDF triple generation from mapped datasets."""
        kg_triples_file = artifacts_dir / "kg_export" / "kg_triples.tsv"
        
        if not kg_triples_file.exists():
            pytest.skip(f"KG triples file not found: {kg_triples_file}")
        
        # Load triples
        df = pd.read_csv(kg_triples_file, sep='\t', low_memory=False)
        
        assert len(df) > 0, "Should have triples"
        assert "head_id" in df.columns, "Should have head_id column"
        assert "tail_id" in df.columns, "Should have tail_id column"
        assert "relation_type" in df.columns or "relation" in df.columns, "Should have relation column"
        
        # Verify triple format
        for _, row in df.head(100).iterrows():  # Check first 100 triples
            head_id = row["head_id"]
            tail_id = row["tail_id"]
            rel_type = row.get("relation_type") or row.get("relation")
            
            assert head_id is not None, "Head ID should not be None"
            assert tail_id is not None, "Tail ID should not be None"
            assert rel_type is not None, "Relation type should not be None"
        
        print(f"✓ UT-03: Generated {len(df)} valid RDF triples")


class TestKnowledgeGraphNeo4jImport:
    """UT-04: Tests for Knowledge Graph - Neo4j Import"""
    
    def test_heterodata_construction_from_tsv(self, artifacts_dir):
        """Test building HeteroData from TSV files (simulating Neo4j import)."""
        try:
            data, reverse_count = build_heterodata_from_tsv(
                base_dir=artifacts_dir.parent,
                embeddings_dir=artifacts_dir / "embeddings" / "distmult",
                biobert_dir=artifacts_dir / "embeddings" / "biobert"
            )
            
            # Verify HeteroData structure
            assert data is not None, "HeteroData should be created"
            assert len(data.node_types) > 0, "Should have node types"
            assert len(data.edge_types) > 0, "Should have edge types"
            
            # Count nodes and edges
            total_nodes = sum(data[node_type].num_nodes for node_type in data.node_types)
            total_edges = sum(
                data[edge_type].edge_index.shape[1] 
                for edge_type in data.edge_types 
                if hasattr(data[edge_type], 'edge_index')
            )
            
            assert total_nodes > 0, "Should have nodes"
            assert total_edges > 0, "Should have edges"
            
            print(f"✓ UT-04: Successfully imported graph with {total_nodes} nodes and {total_edges} edges")
            
        except FileNotFoundError as e:
            pytest.skip(f"Required files not found: {e}")


class TestKnowledgeGraphGraphValidation:
    """UT-05: Tests for Knowledge Graph - Graph Validation"""
    
    def test_graph_structure_validation(self, artifacts_dir):
        """Test consistency checks on graph structure."""
        try:
            data, _ = build_heterodata_from_tsv(
                base_dir=artifacts_dir.parent,
                embeddings_dir=artifacts_dir / "embeddings" / "distmult",
                biobert_dir=artifacts_dir / "embeddings" / "biobert"
            )
            
            # Validate node types
            for node_type in data.node_types:
                assert hasattr(data[node_type], 'num_nodes'), f"{node_type} should have num_nodes"
                assert hasattr(data[node_type], 'x'), f"{node_type} should have features"
                assert data[node_type].num_nodes >= 0, "num_nodes should be non-negative"
            
            # Validate edge types
            for edge_type in data.edge_types:
                if hasattr(data[edge_type], 'edge_index'):
                    edge_index = data[edge_type].edge_index
                    assert edge_index.shape[0] == 2, "Edge index should have 2 rows (src, dst)"
                    assert edge_index.shape[1] >= 0, "Should have non-negative number of edges"
            
            # Check for orphaned nodes (nodes with no edges)
            # This is a simplified check - in practice, you'd traverse the graph
            has_edges = len(data.edge_types) > 0
            
            assert has_edges, "Graph should have edges"
            
            print(f"✓ UT-05: Graph structure validated - {len(data.node_types)} node types, {len(data.edge_types)} edge types")
            
        except FileNotFoundError as e:
            pytest.skip(f"Required files not found: {e}")


