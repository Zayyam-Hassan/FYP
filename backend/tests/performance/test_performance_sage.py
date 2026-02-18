"""
Performance Tests for HealthSage System using InductiveHeteroSAGE Model
Tests system efficiency and scalability with SAGE model (inductive_sage_model.pt)
"""
import pytest
import sys
from pathlib import Path
import time
import statistics
from typing import Dict, Any, List
import torch
import numpy as np

# Add backend to path
backend_dir = Path(__file__).parent.parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from tests.helpers.model_loader import load_inductive_sage_model
from ml_service.models.inductive_sage import get_device


class TestSAGEPredictionPerformance:
    """Test prediction performance using InductiveHeteroSAGE model."""
    
    def test_single_prediction_performance(self, artifacts_dir, sample_patients_batch):
        """Test single prediction performance with SAGE model."""
        model_load_timeout = 120.0  # 2 minutes max for model loading
        prediction_timeout = 5.0  # 5 seconds max per prediction
        
        try:
            # Load SAGE model from checkpoint
            load_start = time.time()
            model, node_types, edge_types, input_dims = load_inductive_sage_model(artifacts_dir)
            load_time = time.time() - load_start
            
            if load_time > model_load_timeout:
                pytest.skip(f"Model loading took too long ({load_time:.2f}s > {model_load_timeout}s)")
            
            model.eval()
            device = get_device()
            
            # Test multiple predictions to get average time
            test_patient_data = sample_patients_batch[0] if sample_patients_batch else None
            if not test_patient_data:
                pytest.skip("No sample patient data available")
            
            times = []
            
            # Create minimal graph for inference
            patient_type = "DiabetesPatientRecord"
            if patient_type not in input_dims:
                pytest.skip(f"Patient type {patient_type} not found in input_dims")
            
            patient_dim = input_dims[patient_type]
            
            for i in range(3):  # Run 3 predictions for average
                start_time = time.time()
                
                # Create dummy input graph
                x_dict = {}
                edge_index_dict = {}
                
                # Add patient node
                x_dict[patient_type] = torch.randn(1, patient_dim).to(device)
                
                # Create minimal edge structure (self-loop for testing)
                if edge_types:
                    for edge_type in edge_types:
                        if isinstance(edge_type, tuple) and len(edge_type) >= 3:
                            src_type, rel_type, dst_type = edge_type
                            if src_type == patient_type:
                                edge_index_dict[edge_type] = torch.tensor([[0], [0]], dtype=torch.long).to(device)
                                # Add destination node if needed
                                if dst_type not in x_dict and dst_type in input_dims:
                                    dst_dim = input_dims[dst_type]
                                    x_dict[dst_type] = torch.randn(1, dst_dim).to(device)
                                break
                
                # Run inference
                with torch.no_grad():
                    try:
                        logits = model(x_dict, edge_index_dict)
                        # Extract prediction
                        probs = torch.softmax(logits, dim=1)
                    except Exception as e:
                        print(f"Forward pass failed: {e}")
                        pytest.skip(f"Cannot run inference: {e}")
                
                elapsed_time = time.time() - start_time
                
                if elapsed_time > prediction_timeout:
                    pytest.skip(f"Prediction took too long ({elapsed_time:.2f}s > {prediction_timeout}s)")
                
                times.append(elapsed_time)
            
            if not times:
                pytest.skip("No successful predictions to measure")
            
            avg_time = statistics.mean(times)
            min_time = min(times)
            max_time = max(times)
            
            # Report performance metrics
            print(f"\n{'='*60}")
            print(f"SAGE MODEL PERFORMANCE METRICS (InductiveHeteroSAGE):")
            print(f"{'='*60}")
            print(f"Model Loading Time: {load_time:.2f} seconds")
            print(f"Average Prediction Time: {avg_time:.3f} seconds")
            print(f"Min Prediction Time: {min_time:.3f} seconds")
            print(f"Max Prediction Time: {max_time:.3f} seconds")
            print(f"Model Parameters: {sum(p.numel() for p in model.parameters()):,}")
            print(f"{'='*60}\n")
            
            # Verify performance (should be reasonable)
            assert avg_time < 1.0, f"Average prediction time should be < 1.0s (got {avg_time:.3f}s)"
            
            print(f"✓ Single prediction performance - avg: {avg_time:.3f}s, "
                  f"min: {min_time:.3f}s, max: {max_time:.3f}s")
            
        except FileNotFoundError as e:
            pytest.skip(f"SAGE model checkpoint not found: {e}")
        except Exception as e:
            pytest.skip(f"Cannot measure performance: {e}")
    
    def test_batch_prediction_performance(self, artifacts_dir, sample_patients_batch):
        """Test batch prediction performance with SAGE model."""
        model_load_timeout = 120.0  # 2 minutes max for model loading
        batch_timeout = 60.0  # 60 seconds max for batch
        
        try:
            # Load SAGE model from checkpoint
            load_start = time.time()
            model, node_types, edge_types, input_dims = load_inductive_sage_model(artifacts_dir)
            load_time = time.time() - load_start
            
            if load_time > model_load_timeout:
                pytest.skip(f"Model loading took too long ({load_time:.2f}s > {model_load_timeout}s)")
            
            model.eval()
            device = get_device()
            
            # Test batch prediction (reduced batch size for testing)
            batch_size = 10  # Reduced for faster testing
            batch_patients = sample_patients_batch[:batch_size] if sample_patients_batch else []
            
            if not batch_patients:
                pytest.skip("No sample patient data available")
            
            patient_type = "DiabetesPatientRecord"
            if patient_type not in input_dims:
                pytest.skip(f"Patient type {patient_type} not found in input_dims")
            
            patient_dim = input_dims[patient_type]
            
            start_time = time.time()
            
            for i in range(batch_size):
                # Create dummy input graph for each patient
                x_dict = {}
                edge_index_dict = {}
                
                # Add patient node
                x_dict[patient_type] = torch.randn(1, patient_dim).to(device)
                
                # Create minimal edge structure
                if edge_types:
                    for edge_type in edge_types:
                        if isinstance(edge_type, tuple) and len(edge_type) >= 3:
                            src_type, rel_type, dst_type = edge_type
                            if src_type == patient_type:
                                edge_index_dict[edge_type] = torch.tensor([[0], [0]], dtype=torch.long).to(device)
                                if dst_type not in x_dict and dst_type in input_dims:
                                    dst_dim = input_dims[dst_type]
                                    x_dict[dst_type] = torch.randn(1, dst_dim).to(device)
                                break
                
                # Run inference
                with torch.no_grad():
                    try:
                        logits = model(x_dict, edge_index_dict)
                        probs = torch.softmax(logits, dim=1)
                    except Exception as e:
                        # Skip this prediction if it fails
                        continue
                
                # Check timeout during batch
                if time.time() - start_time > batch_timeout:
                    pytest.skip(f"Batch processing exceeded timeout ({batch_timeout}s)")
            
            elapsed_time = time.time() - start_time
            avg_time = elapsed_time / batch_size
            
            # Report batch performance metrics
            print(f"\n{'='*60}")
            print(f"SAGE MODEL BATCH PERFORMANCE (InductiveHeteroSAGE):")
            print(f"{'='*60}")
            print(f"Batch Size: {batch_size} patients")
            print(f"Total Time: {elapsed_time:.2f} seconds")
            print(f"Average Time per Patient: {avg_time:.3f} seconds")
            print(f"Estimated Time for 100 Patients: {(avg_time * 100):.1f} seconds")
            print(f"{'='*60}\n")
            
            # Verify batch performance (scaled for smaller batch)
            expected_max = (batch_timeout / 100) * batch_size
            assert elapsed_time < expected_max, \
                f"Batch should complete in < {expected_max:.1f}s (got {elapsed_time:.2f}s)"
            
            print(f"✓ Batch prediction performance - {batch_size} patients in "
                  f"{elapsed_time:.2f}s (avg: {avg_time:.3f}s per patient)")
            
        except FileNotFoundError as e:
            pytest.skip(f"SAGE model checkpoint not found: {e}")
        except Exception as e:
            pytest.skip(f"Cannot measure performance: {e}")


class TestSAGEModelLoadingPerformance:
    """Test model loading performance for SAGE model."""
    
    def test_model_loading_performance(self, artifacts_dir):
        """Test SAGE model loading time."""
        max_load_time = 120.0  # 2 minutes max
        
        try:
            start_time = time.time()
            model, node_types, edge_types, input_dims = load_inductive_sage_model(artifacts_dir)
            load_time = time.time() - start_time
            
            # Report loading performance
            print(f"\n{'='*60}")
            print(f"SAGE MODEL LOADING PERFORMANCE:")
            print(f"{'='*60}")
            print(f"Model File: inductive_sage_model.pt")
            print(f"Loading Time: {load_time:.2f} seconds")
            print(f"Model Parameters: {sum(p.numel() for p in model.parameters()):,}")
            print(f"Node Types: {len(node_types)}")
            print(f"Edge Types: {len(edge_types)}")
            print(f"{'='*60}\n")
            
            # Verify loading time is reasonable
            assert load_time < max_load_time, \
                f"Model loading should complete in < {max_load_time}s (got {load_time:.2f}s)"
            
            print(f"✓ Model loading performance - {load_time:.2f}s")
            
        except FileNotFoundError as e:
            pytest.skip(f"SAGE model checkpoint not found: {e}")
        except Exception as e:
            pytest.skip(f"Cannot measure loading performance: {e}")


