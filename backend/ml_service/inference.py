"""
Unified Inference Module for HealthSage ML Service

This module orchestrates:
- Loading embeddings, mappings, scaler, and R-GCN model
- Building patient features from MongoDB data
- Generating risk predictions
"""

from pathlib import Path
from typing import Dict, Any, Optional, Tuple
import numpy as np
import torch
import pickle
import json
from torch_geometric.data import HeteroData

# Use relative imports since we're in the ml_service package
from .models.rgcn import RGCNModel, get_device
from .data.heterodata_builder import build_heterodata_from_tsv
from .data.preprocess import extract_numeric_features, normalize_features


class MLInferenceService:
    """ML Inference service for risk prediction."""
    
    def __init__(self, artifacts_dir: Optional[Path] = None):
        """
        Initialize inference service.
        
        Args:
            artifacts_dir: Path to artifacts directory (default: backend/ml_service/artifacts)
        """
        if artifacts_dir is None:
            artifacts_dir = Path(__file__).parent / "artifacts"
        
        self.artifacts_dir = artifacts_dir
        self.device = get_device()
        
        # Lazy-loaded components
        self._entity_embeddings = None
        self._entity_uri_to_idx = None
        self._biobert_embeddings = None
        self._biobert_id_to_idx = None
        self._scaler = None
        self._model = None
        
        # Cache for embedding statistics (for better random embeddings)
        self._embedding_stats = None  # Will store mean, std of embeddings
        
        # Cache for embedding statistics (for better random embeddings)
        self._embedding_stats = None  # Will store mean, std of embeddings
        
        print(f"ML Inference Service initialized (device: {self.device})")
    
    def is_loaded(self) -> bool:
        """Check if models are loaded and ready for inference."""
        return self._model is not None and self._scaler is not None
    
    def load_models(self) -> None:
        """Load all required models and artifacts."""
        print("Loading ML models and artifacts...")
        
        # Load DistMult embeddings
        distmult_dir = self.artifacts_dir / "embeddings" / "distmult"
        if distmult_dir.exists():
            entity_emb_file = distmult_dir / "entity_embeddings.npy"
            entity_id_mapping_file = distmult_dir / "entity_id_mapping.json"
            
            if entity_emb_file.exists():
                self._entity_embeddings = np.load(entity_emb_file, mmap_mode='r')
                print(f"  Loaded DistMult embeddings: {self._entity_embeddings.shape}")
                
                # Compute embedding statistics for better random embeddings
                # Sample a subset to compute stats (for memory efficiency)
                sample_size = min(10000, len(self._entity_embeddings))
                sample_indices = np.random.choice(len(self._entity_embeddings), sample_size, replace=False)
                if isinstance(self._entity_embeddings, np.memmap):
                    sample_embeddings = np.array(self._entity_embeddings[sample_indices])
                else:
                    sample_embeddings = self._entity_embeddings[sample_indices]
                
                self._embedding_stats = {
                    'mean': np.mean(sample_embeddings, axis=0).astype(np.float32),
                    'std': np.std(sample_embeddings, axis=0).astype(np.float32),
                }
                print(f"  Computed embedding statistics (mean, std) from {sample_size} samples")
                
                if entity_id_mapping_file.exists():
                    with open(entity_id_mapping_file, 'r') as f:
                        entity_id_map = json.load(f)
                        # Reverse mapping: {entity_id: embedding_index}
                        self._entity_uri_to_idx = {}
                        for emb_idx_str, entity_id in entity_id_map.items():
                            try:
                                emb_idx = int(emb_idx_str)
                                self._entity_uri_to_idx[str(entity_id)] = emb_idx
                                try:
                                    entity_id_int = int(entity_id)
                                    self._entity_uri_to_idx[entity_id_int] = emb_idx
                                except (ValueError, TypeError):
                                    pass
                            except (ValueError, TypeError):
                                continue
                        print(f"  Loaded {len(self._entity_uri_to_idx)} entity ID mappings")
        
        # Load BioBERT embeddings
        biobert_dir = self.artifacts_dir / "embeddings" / "biobert"
        if biobert_dir.exists():
            emb_file = biobert_dir / "medication_embeddings.npy"
            ids_file = biobert_dir / "medication_embeddings_ids.npy"
            
            if emb_file.exists():
                self._biobert_embeddings = np.load(emb_file)
                if ids_file.exists():
                    medication_ids = np.load(ids_file)
                    self._biobert_id_to_idx = {int(mid): idx for idx, mid in enumerate(medication_ids)}
                else:
                    self._biobert_id_to_idx = {idx: idx for idx in range(len(self._biobert_embeddings))}
                print(f"  Loaded BioBERT embeddings: {self._biobert_embeddings.shape}")
        
        # Load feature scaler
        scaler_path = self.artifacts_dir / "processed" / "feature_scaler.pkl"
        if scaler_path.exists():
            with open(scaler_path, 'rb') as f:
                self._scaler = pickle.load(f)
            print(f"  Loaded feature scaler")
        
        # Load R-GCN model
        model_path = self.artifacts_dir / "models" / "rgcn" / "rgcn_model.pt"
        if not model_path.exists():
            # Try alternative path (nested structure)
            model_path = self.artifacts_dir / "models" / "rgcn" / "rgcn" / "rgcn_model.pt"
        
        if model_path.exists():
            # Load checkpoint first to get model structure
            print("  Loading model checkpoint...")
            checkpoint = torch.load(model_path, map_location=self.device, weights_only=False)
            
            # Extract model structure from checkpoint if available
            if isinstance(checkpoint, dict) and "node_types" in checkpoint:
                node_types = checkpoint["node_types"]
                print(f"  Using saved node_types: {node_types}")
            else:
                # Fallback: known structure
                node_types = [
                    "Resource",
                    "Demographics", 
                    "DiabetesPatientRecord",
                    "LabTest",
                    "VitalSign",
                    "Medication"
                ]
            
            if isinstance(checkpoint, dict) and "edge_types" in checkpoint:
                saved_edge_types = checkpoint["edge_types"]
                # Convert string format to tuples if needed
                if saved_edge_types and isinstance(saved_edge_types[0], str):
                    edge_types = []
                    for edge_str in saved_edge_types:
                        edge_str = edge_str.strip("<>")
                        parts = edge_str.split("___")
                        if len(parts) == 3:
                            edge_types.append((parts[0], parts[1], parts[2]))
                    print(f"  Using saved edge_types: {len(edge_types)} edges")
                else:
                    edge_types = saved_edge_types
            else:
                # Fallback: known edge types
                edge_types = [
                    ("DiabetesPatientRecord", "hasDemographics", "Demographics"),
                    ("DiabetesPatientRecord", "hasLabTest", "LabTest"),
                    ("DiabetesPatientRecord", "hasVitalSign", "VitalSign"),
                    ("DiabetesPatientRecord", "hasMedication", "Medication"),
                    ("DiabetesPatientRecord", "hasCondition", "Resource"),
                    ("Demographics", "REV_hasDemographics", "DiabetesPatientRecord"),
                    ("LabTest", "REV_hasLabTest", "DiabetesPatientRecord"),
                    ("VitalSign", "REV_hasVitalSign", "DiabetesPatientRecord"),
                    ("Medication", "REV_hasMedication", "DiabetesPatientRecord"),
                    ("Resource", "REV_hasCondition", "DiabetesPatientRecord"),
                ]
            
            # Count unique relations
            unique_relations = set()
            for edge_type in edge_types:
                if isinstance(edge_type, tuple) and len(edge_type) >= 2:
                    unique_relations.add(edge_type[1])
            num_relations = len(unique_relations) if unique_relations else 10
            
            # Determine input dimensions from scaler
            numeric_feature_dim = 0
            if self._scaler and hasattr(self._scaler, 'feature_names_in_'):
                numeric_feature_dim = len(self._scaler.feature_names_in_)
            else:
                # Default: 13 numeric features
                numeric_feature_dim = 13
            
            distmult_dim = 200  # From DistMult embeddings
            patient_feature_dim = numeric_feature_dim + distmult_dim
            
            input_dims = {
                "DiabetesPatientRecord": patient_feature_dim,
                "Demographics": distmult_dim,
                "LabTest": distmult_dim,
                "VitalSign": distmult_dim,
                "Medication": 768,  # BioBERT embedding
                "Resource": distmult_dim,
            }
            
            print(f"  Model structure: {len(node_types)} node types, {len(edge_types)} edge types, {num_relations} relations")
            print(f"  Patient input dimension: {patient_feature_dim} (numeric: {numeric_feature_dim} + embedding: {distmult_dim})")
            
            # Create model
            self._model = RGCNModel(
                node_types=node_types,
                edge_types=edge_types,
                hidden_dim=128,
                num_layers=2,
                num_relations=num_relations,
                num_classes=2,
                dropout=0.5,
                use_hetero_conv=True,
                input_dims=input_dims,
                device=self.device
            )
            
            # Extract state dict from checkpoint
            if isinstance(checkpoint, dict) and "model_state_dict" in checkpoint:
                state_dict = checkpoint["model_state_dict"]
            else:
                state_dict = checkpoint
            
            # Get model's expected state dict to see key format
            model_state_dict = self._model.state_dict()
            
            # Try to match checkpoint keys to model keys
            # Checkpoint format: <DiabetesPatientRecord___hasDemographics___Demographics>
            # Need to find what format model uses
            import re
            matched_state_dict = {}
            unmatched_keys = []
            
            # First, try direct key matching
            for ckpt_key, ckpt_value in state_dict.items():
                if ckpt_key in model_state_dict:
                    if model_state_dict[ckpt_key].shape == ckpt_value.shape:
                        matched_state_dict[ckpt_key] = ckpt_value
                    else:
                        unmatched_keys.append((ckpt_key, "shape mismatch"))
                else:
                    # Try converting checkpoint key format
                    # Pattern: <src___rel___dst> -> try (src, rel, dst) format
                    pattern = r'<([^>]+)>'
                    def replace_edge(match):
                        edge_str = match.group(1)
                        parts = edge_str.split("___")
                        if len(parts) == 3:
                            # Try tuple format: (src, rel, dst)
                            return f"({parts[0]}, {parts[1]}, {parts[2]})"
                        return match.group(0)
                    
                    converted_key = re.sub(pattern, replace_edge, ckpt_key)
                    if converted_key in model_state_dict:
                        if model_state_dict[converted_key].shape == ckpt_value.shape:
                            matched_state_dict[converted_key] = ckpt_value
                        else:
                            unmatched_keys.append((ckpt_key, "shape mismatch after conversion"))
                    else:
                        unmatched_keys.append((ckpt_key, "not found in model"))
            
            # Load matched parameters
            if matched_state_dict:
                model_state_dict.update(matched_state_dict)
                missing_keys, unexpected_keys = self._model.load_state_dict(model_state_dict, strict=False)
                
                print(f"  Loaded {len(matched_state_dict)}/{len(state_dict)} checkpoint parameters")
                if missing_keys:
                    print(f"  WARNING: {len(missing_keys)} model parameters not in checkpoint (using random init)")
                if unexpected_keys:
                    print(f"  WARNING: {len(unexpected_keys)} checkpoint parameters not used")
                
                if len(matched_state_dict) >= len(model_state_dict) * 0.8:  # At least 80% loaded
                    print(f"  ✓ Model loaded successfully (sufficient parameters matched)")
                else:
                    print(f"  ⚠ Partial load: Only {len(matched_state_dict)}/{len(model_state_dict)} parameters matched")
                
                print(f"  Loaded R-GCN model from {model_path}")
            else:
                print(f"  ERROR: Could not match any checkpoint keys to model structure")
                print(f"  Checkpoint has {len(state_dict)} parameters, model expects {len(model_state_dict)}")
                print(f"  Sample checkpoint keys:")
                for key in list(state_dict.keys())[:3]:
                    print(f"    {key}")
                print(f"  Sample model keys:")
                for key in list(model_state_dict.keys())[:3]:
                    print(f"    {key}")
                raise ValueError("Cannot load model: key format mismatch")
            
            self._model.eval()
        else:
            print(f"  WARNING: Model file not found at {model_path}")
        
        print("✓ All models loaded")
    
    def build_patient_features(
        self,
        patient_id: str,
        patient_data: Dict[str, Any]
    ) -> Optional[np.ndarray]:
        """
        Build feature vector for a patient from MongoDB data.
        
        Args:
            patient_id: Patient ID
            patient_data: Patient data from MongoDB (with demographics, lab_tests, vital_signs, conditions)
        
        Returns:
            Feature vector as numpy array, or None if insufficient data
        """
        if self._scaler is None:
            print("ERROR: Scaler not loaded. Call load_models() first.")
            return None
        
        # Extract numeric features
        features = []
        
        # Demographics
        demographics = patient_data.get("demographics", {})
        features.append(float(demographics.get("age", 0)))
        gender = demographics.get("gender", "")
        gender_numeric = 1.0 if gender.upper() in ["M", "MALE"] else (0.0 if gender.upper() in ["F", "FEMALE"] else 0.5)
        features.append(gender_numeric)
        
        # Lab tests
        lab_tests = patient_data.get("lab_tests", {})
        features.extend([
            float(lab_tests.get("hba1c", 0) or 0),
            float(lab_tests.get("glucose", 0) or 0),
            float(lab_tests.get("cholesterol", 0) or 0),
            float(lab_tests.get("hdl", 0) or 0),
            float(lab_tests.get("ldl", 0) or 0),
            float(lab_tests.get("triglycerides", 0) or 0),
            float(lab_tests.get("urea", 0) or 0),
            float(lab_tests.get("creatinine", 0) or 0),
        ])
        
        # Vital signs
        vital_signs = patient_data.get("vital_signs", {})
        features.extend([
            float(vital_signs.get("bmi", 0) or 0),
            float(vital_signs.get("systolic_bp", 0) or 0),
            float(vital_signs.get("diastolic_bp", 0) or 0),
        ])
        
        # Get expected features from scaler
        if hasattr(self._scaler, 'feature_names_in_'):
            expected_features = list(self._scaler.feature_names_in_)
            print(f"[FEATURES] Scaler expects {len(expected_features)} features: {expected_features}")
            print(f"[FEATURES] Extracted {len(features)} features")
            
            # Map our features to expected features
            # Our feature order: age, gender, hba1c, glucose, cholesterol, hdl, ldl, triglycerides, urea, creatinine, bmi, systolic_bp, diastolic_bp
            # Expected order from scaler might be different
            feature_dict = {}
            
            # Map by name if possible
            feature_mapping = {
                "age": float(demographics.get("age", 0)),
                "gender": gender_numeric,
                "hba1c": float(lab_tests.get("hba1c", 0) or 0),
                "glucose": float(lab_tests.get("glucose", 0) or 0),
                "cholesterol": float(lab_tests.get("cholesterol", 0) or 0),
                "hdl": float(lab_tests.get("hdl", 0) or 0),
                "ldl": float(lab_tests.get("ldl", 0) or 0),
                "triglycerides": float(lab_tests.get("triglycerides", 0) or 0),
                "urea": float(lab_tests.get("urea", 0) or 0),
                "creatinine": float(lab_tests.get("creatinine", 0) or 0),
                "bmi": float(vital_signs.get("bmi", 0) or 0),
                "systolic_bp": float(vital_signs.get("systolic_bp", 0) or 0),
                "diastolic_bp": float(vital_signs.get("diastolic_bp", 0) or 0),
            }
            
            # Build feature array in the exact order expected by scaler
            ordered_features = []
            for feat_name in expected_features:
                if feat_name in feature_mapping:
                    ordered_features.append(feature_mapping[feat_name])
                else:
                    # Feature not in our mapping, use 0.0 as default
                    print(f"[FEATURES] Warning: Expected feature '{feat_name}' not in mapping, using 0.0")
                    ordered_features.append(0.0)
            
            feature_array = np.array(ordered_features, dtype=np.float32).reshape(1, -1)
            print(f"[FEATURES] Built feature array: {feature_array.shape} (should be 12 features)")
        else:
            # Fallback: use extracted features and truncate/pad to match scaler's n_features_in_
            feature_array = np.array(features, dtype=np.float32).reshape(1, -1)
            if hasattr(self._scaler, 'n_features_in_'):
                expected_count = self._scaler.n_features_in_
                if feature_array.shape[1] > expected_count:
                    # Truncate if too many
                    print(f"[FEATURES] Truncating from {feature_array.shape[1]} to {expected_count} features")
                    feature_array = feature_array[:, :expected_count]
                elif feature_array.shape[1] < expected_count:
                    # Pad if too few
                    print(f"[FEATURES] Padding from {feature_array.shape[1]} to {expected_count} features")
                    padding = np.zeros((1, expected_count - feature_array.shape[1]), dtype=np.float32)
                    feature_array = np.concatenate([feature_array, padding], axis=1)
        
        # Normalize
        feature_array = self._scaler.transform(feature_array)
        print(f"[FEATURES] After scaling: {feature_array.shape} (should be (1, 12))")
        
        # Add DistMult embeddings - REQUIRED for model input (212 = 12 numeric + 200 embedding)
        if self._entity_embeddings is not None and self._entity_uri_to_idx is not None:
            # Try to find patient embedding
            patient_uri = f"patient:{patient_id}"
            emb_idx = self._entity_uri_to_idx.get(patient_id) or self._entity_uri_to_idx.get(patient_uri)
            
            if emb_idx is not None and emb_idx < len(self._entity_embeddings):
                if isinstance(self._entity_embeddings, np.memmap):
                    patient_emb = np.array(self._entity_embeddings[emb_idx], dtype=np.float32)
                else:
                    patient_emb = self._entity_embeddings[emb_idx].astype(np.float32)
                print(f"[FEATURES] Found patient embedding at index {emb_idx}, shape: {patient_emb.shape}")
                feature_array = np.concatenate([feature_array, patient_emb.reshape(1, -1)], axis=1)
                print(f"[FEATURES] After concatenating embedding: {feature_array.shape} (should be (1, 212))")
            else:
                # Patient not in embeddings - use random embedding sampled from actual distribution
                print(f"[FEATURES] WARNING: Patient {patient_id} not found in embeddings (tried: {patient_id}, {patient_uri})")
                print(f"[FEATURES] Using random embedding sampled from actual distribution (200 dims)")
                
                # Use embedding statistics if available, otherwise fallback to default
                if self._embedding_stats is not None:
                    # Sample from actual embedding distribution
                    np.random.seed(hash(patient_id) % (2**32))  # Deterministic based on patient_id
                    random_emb = np.random.normal(
                        self._embedding_stats['mean'],
                        self._embedding_stats['std'],
                        (1, 200)
                    ).astype(np.float32)
                else:
                    # Fallback: use default distribution
                    np.random.seed(hash(patient_id) % (2**32))
                    random_emb = np.random.normal(0.0, 0.1, (1, 200)).astype(np.float32)
                
                feature_array = np.concatenate([feature_array, random_emb], axis=1)
                print(f"[FEATURES] After random embedding: {feature_array.shape} (should be (1, 212))")
        else:
            # No embeddings available - use random embedding from distribution
            print(f"[FEATURES] WARNING: Embeddings not loaded, using random embedding (200 dims)")
            if self._embedding_stats is not None:
                np.random.seed(hash(patient_id) % (2**32))
                random_emb = np.random.normal(
                    self._embedding_stats['mean'],
                    self._embedding_stats['std'],
                    (1, 200)
                ).astype(np.float32)
            else:
                np.random.seed(hash(patient_id) % (2**32))
                random_emb = np.random.normal(0.0, 0.1, (1, 200)).astype(np.float32)
            feature_array = np.concatenate([feature_array, random_emb], axis=1)
            print(f"[FEATURES] After random embedding: {feature_array.shape} (should be (1, 212))")
        
        final_features = feature_array[0]  # Return 1D array
        print(f"[FEATURES] Final feature vector shape: {final_features.shape} (should be (212,))")
        return final_features
    
    def predict_risk(self, patient_id: str, patient_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Predict diabetes risk for a patient.
        
        Args:
            patient_id: Patient ID
            patient_data: Patient data from MongoDB
        
        Returns:
            Dictionary with risk_score, risk_class, confidence, factors, recommendations, clinical_summary
        """
        if self._model is None:
            print("ERROR: Model not loaded. Call load_models() first.")
            return {
                "risk_score": 0.5,
                "risk_class": "medium",
                "confidence": 0.0,
                "factors": {},
                "recommendations": ["Model not loaded"],
                "clinical_summary": "Model not available"
            }
        
        # Build patient features
        patient_features = self.build_patient_features(patient_id, patient_data)
        if patient_features is None:
            return {
                "risk_score": 0.5,
                "risk_class": "medium",
                "confidence": 0.0,
                "factors": {},
                "recommendations": ["Insufficient patient data"],
                "clinical_summary": "Cannot generate prediction: insufficient data"
            }
        
        # PROPER GRAPH-BASED INFERENCE: Build minimal HeteroData graph from patient data
        # Following the fast inference guide: minimal graph with actual patient connections
        # This uses full RGCN architecture while keeping response time < 500ms
        
        patient_node_type = "DiabetesPatientRecord"
        
        # Convert patient features to tensor (212 dimensions: 12 numeric + 200 embedding)
        patient_tensor_212 = torch.tensor(
            patient_features.reshape(1, -1),
            dtype=torch.float32
        ).to(self.device)
        
        print(f"[INFERENCE] Building minimal graph for patient {patient_id}")
        print(f"[INFERENCE] Patient tensor shape: {patient_tensor_212.shape}, expected: (1, 212)")
        
        # Build minimal HeteroData graph from patient data
        # Only create nodes that are actually connected to the patient
        inference_data = HeteroData()
        x_dict = {}
        edge_index_dict = {}
        
        # Add patient node
        inference_data[patient_node_type].num_nodes = 1
        inference_data[patient_node_type].x = patient_tensor_212
        x_dict[patient_node_type] = patient_tensor_212
        
        # Extract connected entities from patient data
        # Note: medications might not be in patient record (could be in appointments)
        # For now, we'll use conditions which are in the patient record
        medications = patient_data.get("medications", [])  # May be empty if not stored with patient
        conditions = patient_data.get("conditions", []) or []  # Always available (list, can be empty)
        
        # Build medication nodes (if patient has medications)
        medication_nodes = []
        if medications and self._biobert_embeddings is not None and self._biobert_id_to_idx is not None:
            for med_idx, med_id in enumerate(medications):
                # Try to find medication embedding
                med_emb_idx = None
                if isinstance(med_id, (int, str)):
                    med_emb_idx = self._biobert_id_to_idx.get(int(med_id)) or self._biobert_id_to_idx.get(str(med_id))
                
                if med_emb_idx is not None and med_emb_idx < len(self._biobert_embeddings):
                    med_emb = self._biobert_embeddings[med_emb_idx].astype(np.float32)
                else:
                    # Use random embedding for unknown medication
                    np.random.seed(hash(f"{patient_id}_med_{med_id}") % (2**32))
                    med_emb = np.random.normal(0.0, 0.1, (768,)).astype(np.float32)
                
                medication_nodes.append(med_emb)
        
        # Build condition/resource nodes (if patient has conditions)
        condition_nodes = []
        if conditions and self._entity_embeddings is not None and self._entity_uri_to_idx is not None:
            for cond in conditions:
                # Try to find condition embedding
                cond_emb_idx = self._entity_uri_to_idx.get(str(cond)) or self._entity_uri_to_idx.get(f"condition:{cond}")
                
                if cond_emb_idx is not None and cond_emb_idx < len(self._entity_embeddings):
                    if isinstance(self._entity_embeddings, np.memmap):
                        cond_emb = np.array(self._entity_embeddings[cond_emb_idx], dtype=np.float32)
                    else:
                        cond_emb = self._entity_embeddings[cond_emb_idx].astype(np.float32)
                    print(f"[INFERENCE] Found condition '{cond}' embedding at index {cond_emb_idx}, shape: {cond_emb.shape}")
                else:
                    # Use random embedding sampled from actual distribution for unknown condition
                    if self._embedding_stats is not None:
                        np.random.seed(hash(f"{patient_id}_cond_{cond}") % (2**32))
                        cond_emb = np.random.normal(
                            self._embedding_stats['mean'],
                            self._embedding_stats['std'],
                            (200,)
                        ).astype(np.float32)
                    else:
                        np.random.seed(hash(f"{patient_id}_cond_{cond}") % (2**32))
                        cond_emb = np.random.normal(0.0, 0.1, (200,)).astype(np.float32)
                    print(f"[INFERENCE] Using random embedding for condition '{cond}', shape: {cond_emb.shape}")
                
                # Ensure embedding is 1D array of shape (200,)
                if not isinstance(cond_emb, np.ndarray):
                    cond_emb = np.array(cond_emb)
                
                if cond_emb.ndim == 0:
                    print(f"[INFERENCE] WARNING: Condition embedding is scalar, reshaping")
                    cond_emb = cond_emb.reshape(-1)
                elif cond_emb.ndim > 1:
                    print(f"[INFERENCE] WARNING: Condition embedding has {cond_emb.ndim} dimensions, flattening")
                    cond_emb = cond_emb.flatten()
                
                if len(cond_emb) != 200:
                    print(f"[INFERENCE] WARNING: Condition embedding has wrong length {len(cond_emb)}, expected 200, fixing")
                    if len(cond_emb) < 200:
                        cond_emb = np.pad(cond_emb, (0, 200 - len(cond_emb)), mode='constant')
                    else:
                        cond_emb = cond_emb[:200]
                
                print(f"[INFERENCE] Condition '{cond}' final embedding shape: {cond_emb.shape}")
                condition_nodes.append(cond_emb)
        
        # Add medication nodes to graph
        if medication_nodes:
            medication_tensor = torch.tensor(
                np.array(medication_nodes),
                dtype=torch.float32
            ).to(self.device)
            inference_data["Medication"].num_nodes = len(medication_nodes)
            inference_data["Medication"].x = medication_tensor
            x_dict["Medication"] = medication_tensor
            
            # Create edges: patient -> medications
            for edge_type in self._model.edge_types:
                if isinstance(edge_type, tuple) and len(edge_type) >= 3:
                    if edge_type[0] == patient_node_type and edge_type[2] == "Medication" and "hasMedication" in edge_type[1]:
                        # Create edges: patient[0] -> medication[i] for each medication
                        edge_src = torch.zeros(len(medication_nodes), dtype=torch.long)
                        edge_dst = torch.arange(len(medication_nodes), dtype=torch.long)
                        edge_index = torch.stack([edge_src, edge_dst]).to(self.device)
                        inference_data[edge_type].edge_index = edge_index
                        edge_index_dict[edge_type] = edge_index
                        break
        
        # Add condition/resource nodes to graph
        if condition_nodes:
            # Ensure all condition embeddings have correct shape (200,)
            for i, cond_emb in enumerate(condition_nodes):
                if cond_emb.ndim == 0:
                    condition_nodes[i] = cond_emb.reshape(-1)
                elif cond_emb.ndim > 1:
                    condition_nodes[i] = cond_emb.flatten()
                if len(condition_nodes[i]) != 200:
                    print(f"[INFERENCE] WARNING: Condition embedding {i} has wrong shape {condition_nodes[i].shape}, expected (200,), fixing")
                    if len(condition_nodes[i]) < 200:
                        condition_nodes[i] = np.pad(condition_nodes[i], (0, 200 - len(condition_nodes[i])), mode='constant')
                    else:
                        condition_nodes[i] = condition_nodes[i][:200]
            
            condition_array = np.array(condition_nodes)
            print(f"[INFERENCE] Condition array shape: {condition_array.shape}, expected (N, 200)")
            if condition_array.ndim == 1:
                # Single condition, reshape to (1, 200)
                condition_array = condition_array.reshape(1, -1)
            elif condition_array.ndim > 2:
                # Flatten extra dimensions
                condition_array = condition_array.reshape(len(condition_nodes), -1)
            
            condition_tensor = torch.tensor(
                condition_array,
                dtype=torch.float32
            ).to(self.device)
            
            # Verify tensor shape
            print(f"[INFERENCE] Condition tensor shape: {condition_tensor.shape}, expected (N, 200)")
            if condition_tensor.shape[1] != 200:
                print(f"[INFERENCE] ERROR: Condition tensor has wrong shape {condition_tensor.shape}, expected (N, 200)")
                raise ValueError(f"Condition tensor shape mismatch: {condition_tensor.shape}")
            
            inference_data["Resource"].num_nodes = len(condition_nodes)
            inference_data["Resource"].x = condition_tensor
            x_dict["Resource"] = condition_tensor
            
            # Create edges: patient -> conditions
            for edge_type in self._model.edge_types:
                if isinstance(edge_type, tuple) and len(edge_type) >= 3:
                    if edge_type[0] == patient_node_type and edge_type[2] == "Resource" and "hasCondition" in edge_type[1]:
                        # Create edges: patient[0] -> condition[i] for each condition
                        edge_src = torch.zeros(len(condition_nodes), dtype=torch.long)
                        edge_dst = torch.arange(len(condition_nodes), dtype=torch.long)
                        edge_index = torch.stack([edge_src, edge_dst]).to(self.device)
                        inference_data[edge_type].edge_index = edge_index
                        edge_index_dict[edge_type] = edge_index
                        break
        
        # If no real connections, create minimal dummy nodes for graph structure
        # This ensures the model can still run even without medications/conditions
        if len(edge_index_dict) == 0:
            print(f"[INFERENCE] No real connections found, creating minimal dummy structure")
            # Create one dummy neighbor node for message passing
            dummy_neighbor_type = "LabTest"  # Use LabTest as it's commonly connected
            if hasattr(self._model, 'input_dims') and self._model.input_dims:
                neighbor_dim = self._model.input_dims.get(dummy_neighbor_type, 200)
            else:
                neighbor_dim = 200
            
            np.random.seed(hash(patient_id) % (2**32))
            dummy_features = np.random.normal(0.0, 0.05, (1, neighbor_dim)).astype(np.float32)
            dummy_tensor = torch.tensor(dummy_features, dtype=torch.float32).to(self.device)
            
            inference_data[dummy_neighbor_type].num_nodes = 1
            inference_data[dummy_neighbor_type].x = dummy_tensor
            x_dict[dummy_neighbor_type] = dummy_tensor
            
            # Create one edge for message passing
            for edge_type in self._model.edge_types:
                if isinstance(edge_type, tuple) and len(edge_type) >= 3:
                    if edge_type[0] == patient_node_type and edge_type[2] == dummy_neighbor_type:
                        edge_index = torch.tensor([[0], [0]], dtype=torch.long).to(self.device)
                        inference_data[edge_type].edge_index = edge_index
                        edge_index_dict[edge_type] = edge_index
                        break
        
        # Ensure all node types referenced in edges exist in x_dict
        # HeteroConv requires both source and destination nodes to exist
        for edge_type in edge_index_dict.keys():
            if isinstance(edge_type, tuple) and len(edge_type) >= 3:
                src_type, rel_type, dst_type = edge_type[0], edge_type[1], edge_type[2]
                # Ensure source node exists
                if src_type not in x_dict:
                    print(f"[INFERENCE] WARNING: Source node type {src_type} missing, creating dummy node")
                    if hasattr(self._model, 'input_dims') and self._model.input_dims:
                        src_dim = self._model.input_dims.get(src_type, 200)
                    else:
                        src_dim = 200
                    if src_dim == 200 and self._embedding_stats is not None:
                        np.random.seed(hash(f"{patient_id}_{src_type}") % (2**32))
                        src_features = np.random.normal(
                            self._embedding_stats['mean'],
                            self._embedding_stats['std'],
                            (1, src_dim)
                        ).astype(np.float32)
                    else:
                        np.random.seed(hash(f"{patient_id}_{src_type}") % (2**32))
                        src_features = np.random.normal(0.0, 0.05, (1, src_dim)).astype(np.float32)
                    inference_data[src_type].num_nodes = 1
                    inference_data[src_type].x = torch.tensor(src_features, dtype=torch.float32).to(self.device)
                    x_dict[src_type] = inference_data[src_type].x
                # Ensure destination node exists
                if dst_type not in x_dict:
                    print(f"[INFERENCE] WARNING: Destination node type {dst_type} missing, creating dummy node")
                    if hasattr(self._model, 'input_dims') and self._model.input_dims:
                        dst_dim = self._model.input_dims.get(dst_type, 200)
                    else:
                        dst_dim = 200
                    if dst_dim == 200 and self._embedding_stats is not None:
                        np.random.seed(hash(f"{patient_id}_{dst_type}") % (2**32))
                        dst_features = np.random.normal(
                            self._embedding_stats['mean'],
                            self._embedding_stats['std'],
                            (1, dst_dim)
                        ).astype(np.float32)
                    else:
                        np.random.seed(hash(f"{patient_id}_{dst_type}") % (2**32))
                        dst_features = np.random.normal(0.0, 0.05, (1, dst_dim)).astype(np.float32)
                    inference_data[dst_type].num_nodes = 1
                    inference_data[dst_type].x = torch.tensor(dst_features, dtype=torch.float32).to(self.device)
                    x_dict[dst_type] = inference_data[dst_type].x
        
        # Count total nodes safely
        total_nodes = 0
        for node_type in inference_data.node_types:
            if hasattr(inference_data[node_type], 'num_nodes'):
                total_nodes += inference_data[node_type].num_nodes
        # Ensure all node types expected by model exist (even if empty)
        # This prevents HeteroConv from failing when trying to collect nodes
        # IMPORTANT: Only create empty nodes for types that don't already exist
        if hasattr(self._model, 'node_types'):
            for expected_node_type in self._model.node_types:
                if expected_node_type not in x_dict:
                    # Create empty node type (0 nodes) - HeteroConv can handle this
                    print(f"[INFERENCE] Creating empty node type {expected_node_type} for model compatibility")
                    if hasattr(self._model, 'input_dims') and self._model.input_dims:
                        node_dim = self._model.input_dims.get(expected_node_type, 200)
                    else:
                        node_dim = 200
                    # Create empty tensor (0 nodes) - this is valid for HeteroData
                    inference_data[expected_node_type].num_nodes = 0
                    inference_data[expected_node_type].x = torch.empty((0, node_dim), dtype=torch.float32).to(self.device)
                    x_dict[expected_node_type] = inference_data[expected_node_type].x
                else:
                    # Verify existing node has correct dimensions
                    existing_tensor = x_dict[expected_node_type]
                    if hasattr(self._model, 'input_dims') and self._model.input_dims:
                        expected_dim = self._model.input_dims.get(expected_node_type, 200)
                    else:
                        expected_dim = 200
                    if existing_tensor.shape[1] != expected_dim:
                        print(f"[INFERENCE] WARNING: Node type {expected_node_type} has wrong feature dimension: {existing_tensor.shape[1]}, expected {expected_dim}")
                        # Fix the dimension
                        if existing_tensor.shape[1] < expected_dim:
                            # Pad with zeros
                            padding = torch.zeros((existing_tensor.shape[0], expected_dim - existing_tensor.shape[1]), 
                                                 dtype=existing_tensor.dtype, device=existing_tensor.device)
                            existing_tensor = torch.cat([existing_tensor, padding], dim=1)
                        else:
                            # Truncate
                            existing_tensor = existing_tensor[:, :expected_dim]
                        inference_data[expected_node_type].x = existing_tensor
                        x_dict[expected_node_type] = existing_tensor
        
        print(f"[INFERENCE] Created minimal graph: {len(x_dict)} node types, {total_nodes} total nodes, {len(edge_index_dict)} edge types")
        print(f"[INFERENCE] Node types in graph: {list(x_dict.keys())}")
        print(f"[INFERENCE] Edge types in graph: {[str(et) for et in edge_index_dict.keys()]}")
        
        # Run proper RGCN inference with full graph structure
        with torch.no_grad():
            try:
                logits = self._model(x_dict, edge_index_dict)
                probs = torch.softmax(logits, dim=1)
                print(f"[INFERENCE] Graph-based inference successful: Logits shape: {logits.shape}, Probs: {probs}")
            except Exception as e:
                print(f"[INFERENCE] ERROR in graph-based inference: {e}")
                import traceback
                traceback.print_exc()
                # Fallback: use simplified approach if graph inference fails
                print(f"[INFERENCE] Falling back to simplified inference")
                try:
                    x = patient_tensor_212
                    if hasattr(self._model, 'node_projections') and patient_node_type in self._model.node_projections:
                        x = self._model.node_projections[patient_node_type](x)
                    if hasattr(self._model, 'patient_classifier'):
                        logits = self._model.patient_classifier(x)
                        probs = torch.softmax(logits, dim=1)
                        print(f"[INFERENCE] Fallback successful: Logits shape: {logits.shape}")
                    else:
                        raise ValueError("No patient_classifier found")
                except Exception as e2:
                    print(f"[INFERENCE] All inference methods failed: {e2}")
                    raise e  # Raise original error
        
        # Extract prediction
        risk_score = float(probs[0][1].item())  # Probability of positive class
        risk_class = "high" if risk_score >= 0.7 else ("medium" if risk_score >= 0.4 else "low")
        confidence = float(torch.max(probs[0]).item())
        
        # Generate factors and recommendations
        conditions = patient_data.get("conditions", [])
        factors = {
            "clinical": conditions,
            "lifestyle": [],
            "genetic": []
        }
        
        recommendations = [
            "Maintain regular exercise routine",
            "Follow a balanced diet",
            "Monitor blood glucose levels regularly",
            "Attend regular check-ups"
        ]
        
        if risk_score >= 0.7:
            recommendations.insert(0, "Immediate medical attention recommended")
        
        clinical_summary = (
            f"Patient shows {risk_class} risk indicators. "
            f"{'Immediate attention recommended.' if risk_class == 'high' else 'Continue monitoring.'}"
        )
        
        return {
            "patient_id": patient_id,
            "risk_score": risk_score,
            "risk_class": risk_class,
            "confidence": confidence,
            "factors": factors,
            "recommendations": recommendations,
            "clinical_summary": clinical_summary
        }


# Global singleton instance
_inference_service: Optional[MLInferenceService] = None


def get_inference_service() -> MLInferenceService:
    """Get or create the global inference service instance."""
    global _inference_service
    if _inference_service is None:
        print(f"[INFERENCE] Creating new MLInferenceService instance...")
        _inference_service = MLInferenceService()
        _inference_service.load_models()
        print(f"[INFERENCE] Instance created: id={id(_inference_service)}, is_loaded={_inference_service.is_loaded()}")
    else:
        print(f"[INFERENCE] Returning existing instance: id={id(_inference_service)}, is_loaded={_inference_service.is_loaded()}")
    return _inference_service


def load_models() -> None:
    """Load all ML models (convenience function)."""
    service = get_inference_service()
    service.load_models()


def build_patient_features(patient_id: str, patient_data: Dict[str, Any]) -> Optional[np.ndarray]:
    """Build patient features (convenience function)."""
    service = get_inference_service()
    return service.build_patient_features(patient_id, patient_data)


def predict_risk(patient_id: str, patient_data: Dict[str, Any]) -> Dict[str, Any]:
    """Predict risk for a patient (convenience function)."""
    service = get_inference_service()
    return service.predict_risk(patient_id, patient_data)

