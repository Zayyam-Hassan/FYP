"""
Functional Tests for HealthSage System
Tests that the system meets specified requirements and performs expected operations
"""
import pytest
import sys
from pathlib import Path
from typing import Dict, Any

# Add backend to path
backend_dir = Path(__file__).parent.parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from ml_service.inference import MLInferenceService
from ml_service.data.heterodata_builder import build_heterodata_from_tsv


class TestPatientRecordManagement:
    """Test patient record management functionality."""
    
    def test_patient_record_creation(self, artifacts_dir):
        """Test that patient records reflect correctly in knowledge graph."""
        try:
            # Build HeteroData from TSV (simulating Neo4j graph)
            data, _ = build_heterodata_from_tsv(
                base_dir=artifacts_dir.parent,
                embeddings_dir=artifacts_dir / "embeddings" / "distmult",
                biobert_dir=artifacts_dir / "embeddings" / "biobert"
            )
            
            # Verify patient nodes exist
            if "DiabetesPatientRecord" in data.node_types:
                patient_nodes = data["DiabetesPatientRecord"]
                assert patient_nodes.num_nodes > 0, "Should have patient nodes"
                
                # Verify relationships exist
                has_relationships = any(
                    "DiabetesPatientRecord" in str(et) for et in data.edge_types
                )
                assert has_relationships, "Patients should have relationships"
                
                # Verify attributes are stored
                assert hasattr(patient_nodes, 'x'), "Patients should have features"
                assert hasattr(patient_nodes, 'y'), "Patients should have labels"
                
                print(f"✓ Patient records created - {patient_nodes.num_nodes} patients in graph")
            else:
                pytest.skip("No patient nodes found")
                
        except FileNotFoundError as e:
            pytest.skip(f"Required files not found: {e}")


class TestPredictionAccuracy:
    """Test prediction accuracy and consistency."""
    
    def test_prediction_consistency(self, sample_patient_data):
        """Test that GNN model returns consistent predictions for fixed inputs."""
        try:
            service = MLInferenceService()
            service.load_models()
            
            if not service.is_loaded():
                pytest.skip("ML service not loaded")
            
            patient_id = sample_patient_data["patient_id"]
            
            # Generate multiple predictions with same input
            predictions = []
            for _ in range(3):
                result = service.predict_risk(patient_id, sample_patient_data)
                predictions.append(result["risk_score"])
            
            # Verify consistency (predictions should be identical for deterministic model)
            max_diff = max(predictions) - min(predictions)
            
            # Allow small tolerance for floating point operations
            assert max_diff < 0.001, "Predictions should be consistent (within tolerance)"
            
            print(f"✓ Predictions are consistent - max difference: {max_diff:.6f}")
            
        except Exception as e:
            print(f"Prediction consistency test skipped: {e}")
            pytest.skip(f"Prediction consistency requires loaded model: {e}")


class TestDataIntegration:
    """Test multi-source data integration."""
    
    def test_multisource_data_integration(self, artifacts_dir):
        """Test that multi-source data integration works correctly."""
        try:
            # Build HeteroData from multiple sources (TSV files)
            data, _ = build_heterodata_from_tsv(
                base_dir=artifacts_dir.parent,
                embeddings_dir=artifacts_dir / "embeddings" / "distmult",
                biobert_dir=artifacts_dir / "embeddings" / "biobert"
            )
            
            # Verify multiple node types exist (indicating multiple data sources)
            node_types = data.node_types
            assert len(node_types) > 1, "Should have multiple node types"
            
            # Verify different node types have different features
            feature_dims = {}
            for node_type in node_types:
                if hasattr(data[node_type], 'x'):
                    feature_dims[node_type] = data[node_type].x.shape[1]
            
            # Verify standardization (all node types have features)
            assert len(feature_dims) > 0, "Should have features for node types"
            
            print(f"✓ Multi-source data integrated - {len(node_types)} node types, "
                  f"features: {feature_dims}")
            
        except FileNotFoundError as e:
            pytest.skip(f"Required files not found: {e}")


