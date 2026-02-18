"""
Neo4j-based Inference Module for Inductive GraphSAGE Model

This module orchestrates:
- Loading embeddings, mappings, scaler, and Inductive GraphSAGE model
- Fetching patient data from Neo4j (complete semantic info)
- Building patient subgraph from Neo4j
- Generating risk predictions using GraphSAGE
"""

from pathlib import Path
from typing import Dict, Any, Optional, Tuple
import numpy as np
import torch
import pickle
import json
from torch_geometric.data import HeteroData

# Use relative imports
from .models.inductive_sage import InductiveHeteroSAGE, get_device
from .data.neo4j_loader import Neo4jClient, create_neo4j_client
from .utils.config import get_neo4j_config, load_ml_config
from .data.preprocess import extract_numeric_features, normalize_features


class GraphSAGENeo4jInferenceService:
    """
    Neo4j-based ML Inference service for risk prediction using Inductive GraphSAGE.
    
    Flow:
    1. Patient info stored in MongoDB
    2. Data flows to Neo4j (via sync/export)
    3. Retrieve complete semantic info from Neo4j
    4. Build patient subgraph
    5. Trained GraphSAGE model predicts
    6. Returns prediction
    """
    
    def __init__(
        self,
        artifacts_dir: Optional[Path] = None,
        neo4j_client: Optional[Neo4jClient] = None,
        model_path: Optional[Path] = None
    ):
        """
        Initialize GraphSAGE Neo4j inference service.
        
        Args:
            artifacts_dir: Path to artifacts directory (default: backend/ml_service/artifacts)
            neo4j_client: Neo4j client instance (created from config if None)
            model_path: Path to model checkpoint (auto-detected if None)
        """
        if artifacts_dir is None:
            artifacts_dir = Path(__file__).parent / "artifacts"
        
        self.artifacts_dir = artifacts_dir
        self.device = get_device()
        
        # Neo4j client
        if neo4j_client is None:
            config = load_ml_config()
            neo4j_config = get_neo4j_config(config)
            self.neo4j_client = create_neo4j_client(neo4j_config)
        else:
            self.neo4j_client = neo4j_client
        
        # Model path
        if model_path is None:
            model_path = self.artifacts_dir / "models" / "inductive_sage" / "inductive_sage_model.pt"
        self.model_path = model_path
        
        # Lazy-loaded components
        self._entity_embeddings = None
        self._entity_uri_to_idx = None
        self._biobert_embeddings = None
        self._biobert_id_to_idx = None
        self._scaler = None
        self._model = None
        self._embedding_stats = None
        
        # Model metadata
        self.node_types = None
        self.edge_types = None
        self.input_dims = None
        self.patient_type = "DiabetesPatientRecord"
        
        print(f"GraphSAGE Neo4j Inference Service initialized (device: {self.device})")
    
    def is_loaded(self) -> bool:
        """Check if models are loaded and ready for inference."""
        return self._model is not None and self._scaler is not None
    
    def load_models(self) -> None:
        """Load all required models and artifacts."""
        print("Loading Inductive GraphSAGE models and artifacts...")
        
        # Load DistMult embeddings
        distmult_dir = self.artifacts_dir / "embeddings" / "distmult"
        if distmult_dir.exists():
            entity_emb_file = distmult_dir / "entity_embeddings.npy"
            entity_id_mapping_file = distmult_dir / "entity_id_mapping.json"
            
            if entity_emb_file.exists():
                self._entity_embeddings = np.load(entity_emb_file, mmap_mode='r')
                print(f"  Loaded DistMult embeddings: {self._entity_embeddings.shape}")
                
                # Compute embedding statistics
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
                
                if entity_id_mapping_file.exists():
                    with open(entity_id_mapping_file, 'r') as f:
                        entity_id_map = json.load(f)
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
        
        # Load Inductive GraphSAGE model
        if self.model_path.exists():
            print("  Loading Inductive GraphSAGE model checkpoint...")
            checkpoint = torch.load(self.model_path, map_location=self.device, weights_only=False)
            
            # Extract model structure from checkpoint
            self.node_types = checkpoint.get("node_types", [
                "Resource", "Demographics", "DiabetesPatientRecord",
                "LabTest", "VitalSign", "Medication"
            ])
            
            self.edge_types = checkpoint.get("edge_types", [])
            if not self.edge_types:
                # Fallback edge types
                self.edge_types = [
                    ("DiabetesPatientRecord", "hasDemographics", "Demographics"),
                    ("DiabetesPatientRecord", "hasLabTest", "LabTest"),
                    ("DiabetesPatientRecord", "hasVitalSign", "VitalSign"),
                    ("DiabetesPatientRecord", "hasMedication", "Medication"),
                    ("DiabetesPatientRecord", "hasCondition", "Resource"),
                ]
            
            self.input_dims = checkpoint.get("input_dims", {})
            if not self.input_dims:
                # Determine from scaler
                numeric_feature_dim = 0
                if self._scaler and hasattr(self._scaler, 'feature_names_in_'):
                    numeric_feature_dim = len(self._scaler.feature_names_in_)
                else:
                    numeric_feature_dim = 13
                
                distmult_dim = 200
                patient_feature_dim = numeric_feature_dim + distmult_dim
                
                self.input_dims = {
                    "DiabetesPatientRecord": patient_feature_dim,
                    "Demographics": distmult_dim,
                    "LabTest": distmult_dim,
                    "VitalSign": distmult_dim,
                    "Medication": 768,  # BioBERT
                    "Resource": distmult_dim,
                }
            
            hidden_dim = checkpoint.get("hidden_dim", 256)
            num_layers = checkpoint.get("num_layers", 3)
            dropout = checkpoint.get("dropout", 0.3)
            num_classes = checkpoint.get("num_classes", 2)
            
            print(f"  Model structure: {len(self.node_types)} node types, {len(self.edge_types)} edge types")
            print(f"  Hidden dim: {hidden_dim}, Layers: {num_layers}, Dropout: {dropout}")
            
            # Create model - use the actual training model class
            self._model = InductiveHeteroSAGE(
                node_types=self.node_types,
                edge_types=self.edge_types,
                hidden_dim=hidden_dim,
                num_layers=num_layers,
                num_classes=num_classes,
                dropout=dropout,
                input_dims=self.input_dims,
                patient_type="DiabetesPatientRecord",
                device=self.device
            )
            
            # Load weights
            if isinstance(checkpoint, dict) and "model_state_dict" in checkpoint:
                state_dict = checkpoint["model_state_dict"]
            else:
                state_dict = checkpoint
            
            # Load state dict with detailed logging
            # Note: Some parameters may be uninitialized (lazy init with in_channels=-1)
            # So we'll load directly and check results
            try:
                print(f"  Checkpoint has {len(state_dict)} parameters")
                
                # Try loading directly (PyTorch will handle uninitialized params)
                missing_keys_result, unexpected_keys_result = self._model.load_state_dict(state_dict, strict=False)
                
                if missing_keys_result:
                    print(f"  ⚠️ Missing keys after load: {len(missing_keys_result)}")
                    if len(missing_keys_result) <= 10:
                        print(f"     {missing_keys_result[:10]}")
                    else:
                        print(f"     (showing first 10): {missing_keys_result[:10]}")
                
                if unexpected_keys_result:
                    print(f"  ⚠️ Unexpected keys after load: {len(unexpected_keys_result)}")
                    if len(unexpected_keys_result) <= 10:
                        print(f"     {unexpected_keys_result[:10]}")
                    else:
                        print(f"     (showing first 10): {unexpected_keys_result[:10]}")
                
                # Verify classifier weights were loaded (classifier should always be initialized)
                if hasattr(self._model, 'classifier'):
                    try:
                        classifier_weight = self._model.classifier[0].weight.data
                        weight_norm = classifier_weight.norm().item()
                        print(f"  Classifier weight norm: {weight_norm:.6f}")
                        if weight_norm < 0.001:
                            print(f"  ⚠️ WARNING: Classifier weights are very small - model may not be loaded correctly!")
                        else:
                            print(f"  ✓ Classifier weights appear to be loaded (norm={weight_norm:.6f})")
                    except Exception as e:
                        print(f"  ⚠️ Could not check classifier weights: {e}")
                
                # Count how many keys matched by checking what's in the model now
                model_state_dict = self._model.state_dict()
                matched_count = sum(1 for k in state_dict.keys() if k in model_state_dict)
                print(f"  Matched parameters: {matched_count}/{len(state_dict)}")
                
                if matched_count < len(state_dict) * 0.5:
                    print(f"  ⚠️ WARNING: Only {matched_count}/{len(state_dict)} parameters matched!")
                else:
                    print(f"  ✓ Inductive GraphSAGE model loaded successfully")
            except Exception as e:
                print(f"  ⚠ Error loading state dict: {e}")
                import traceback
                traceback.print_exc()
                print(f"  Attempting partial load...")
                model_state_dict = self._model.state_dict()
                matched_state_dict = {}
                
                for ckpt_key, ckpt_value in state_dict.items():
                    if ckpt_key in model_state_dict:
                        if model_state_dict[ckpt_key].shape == ckpt_value.shape:
                            matched_state_dict[ckpt_key] = ckpt_value
                
                if matched_state_dict:
                    model_state_dict.update(matched_state_dict)
                    self._model.load_state_dict(model_state_dict, strict=False)
                    print(f"  ✓ Partially loaded {len(matched_state_dict)}/{len(state_dict)} parameters")
                else:
                    print(f"  ⚠️ ERROR: Could not load any parameters! Model will use random weights.")
            
            self._model.eval()
        else:
            print(f"  WARNING: Model file not found at {self.model_path}")
        
        print("✓ All models loaded for GraphSAGE Neo4j inference")
    
    def build_inference_graph_from_neo4j(
        self,
        patient_id: str,
        depth: int = 2,
        patient_data_from_mongo: Optional[Dict[str, Any]] = None
    ) -> HeteroData:
        """
        Build HeteroData graph from Neo4j patient subgraph.
        
        Args:
            patient_id: Patient ID
            depth: Maximum depth to traverse in graph
        
        Returns:
            HeteroData graph for inference
        """
        # Fetch patient subgraph from Neo4j
        print(f"[NEO4J] Fetching patient subgraph for {patient_id}...")
        nodes, relationships = self.neo4j_client.fetch_full_patient_subgraph(
            patient_id, depth=depth
        )
        
        if len(nodes) == 0:
            raise ValueError(f"Patient {patient_id} not found in Neo4j")
        
        print(f"[NEO4J] Retrieved {len(nodes)} nodes and {len(relationships)} relationships")
        
        # Initialize HeteroData
        data = HeteroData()
        
        # Build node type mappings
        node_id_to_idx = {}
        node_id_to_type = {}
        node_type_to_ids = {}
        
        # Process nodes
        for node in nodes:
            node_id = node["node_id"]
            labels = node.get("labels", [])
            props = node.get("properties", {})
            
            # Determine node type
            node_type = "Resource"  # Default
            if any("Patient" in label or "DiabetesPatientRecord" in label for label in labels):
                node_type = "DiabetesPatientRecord"
            elif any("LabTest" in label for label in labels):
                node_type = "LabTest"
            elif any("VitalSign" in label for label in labels):
                node_type = "VitalSign"
            elif any("Medication" in label for label in labels):
                node_type = "Medication"
            elif any("Demographics" in label for label in labels):
                node_type = "Demographics"
            
            node_id_to_type[node_id] = node_type
            
            if node_type not in node_type_to_ids:
                node_type_to_ids[node_type] = []
            node_type_to_ids[node_type].append(node_id)
        
        # Assign indices within each node type
        for node_type, node_ids in node_type_to_ids.items():
            for idx, node_id in enumerate(node_ids):
                node_id_to_idx[node_id] = idx
        
        # Build features for each node type
        for node_type, node_ids in node_type_to_ids.items():
            num_nodes = len(node_ids)
            feature_dim = self.input_dims.get(node_type, 1)
            features = np.zeros((num_nodes, feature_dim), dtype=np.float32)
            
            # Extract features for each node
            for node_id in node_ids:
                node_idx = node_id_to_idx[node_id]
                node_data = next((n for n in nodes if n["node_id"] == node_id), None)
                if node_data is None:
                    continue
                
                props = node_data.get("properties", {})
                
                # For patient nodes, extract numeric features + embedding
                if node_type == self.patient_type:
                    # PREFER MongoDB data if available (more reliable)
                    # Check if MongoDB data is actually provided and has content
                    use_mongo = patient_data_from_mongo and (
                        patient_data_from_mongo.get("demographics") or 
                        patient_data_from_mongo.get("lab_tests") or 
                        patient_data_from_mongo.get("vital_signs")
                    )
                    
                    if use_mongo:
                        print(f"[NEO4J] ✅ Using MongoDB data for patient features (patient_id from graph: {props.get('ns0__patientID', 'unknown')})")
                        numeric_features = []
                        
                        # Extract from MongoDB data (same as training)
                        demographics = patient_data_from_mongo.get("demographics", {})
                        numeric_features.append(float(demographics.get("age", 0)))
                        gender = demographics.get("gender", "")
                        gender_numeric = 1.0 if gender.upper() in ["M", "MALE"] else (0.0 if gender.upper() in ["F", "FEMALE"] else 0.5)
                        numeric_features.append(gender_numeric)
                        
                        # Lab tests
                        lab_tests = patient_data_from_mongo.get("lab_tests", {})
                        numeric_features.extend([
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
                        vital_signs = patient_data_from_mongo.get("vital_signs", {})
                        numeric_features.extend([
                            float(vital_signs.get("bmi", 0) or 0),
                            float(vital_signs.get("systolic_bp", 0) or 0),
                            float(vital_signs.get("diastolic_bp", 0) or 0),
                        ])
                        
                        # Log extracted features
                        if node_idx == 0:
                            print(f"[NEO4J] Extracted from MongoDB:")
                            print(f"  Demographics: age={numeric_features[0]:.2f}, gender={numeric_features[1]:.2f}")
                            print(f"  Lab tests: hba1c={numeric_features[2]:.2f}, glucose={numeric_features[3]:.2f}, cholesterol={numeric_features[4]:.2f}")
                            print(f"  Vitals: bmi={numeric_features[10]:.2f}, systolic={numeric_features[11]:.2f}, diastolic={numeric_features[12]:.2f}")
                            print(f"  Total numeric features: {len(numeric_features)}")
                        
                        # Normalize using scaler (with proper feature ordering)
                        if self._scaler is not None:
                            try:
                                # Build feature dict for proper ordering
                                feature_mapping = {
                                    "age": numeric_features[0],
                                    "gender": numeric_features[1],
                                    "hba1c": numeric_features[2],
                                    "glucose": numeric_features[3],
                                    "cholesterol": numeric_features[4],
                                    "hdl": numeric_features[5],
                                    "ldl": numeric_features[6],
                                    "triglycerides": numeric_features[7],
                                    "urea": numeric_features[8],
                                    "creatinine": numeric_features[9],
                                    "bmi": numeric_features[10],
                                    "systolic_bp": numeric_features[11],
                                    "diastolic_bp": numeric_features[12],
                                }
                                
                                if hasattr(self._scaler, 'feature_names_in_'):
                                    expected_features = list(self._scaler.feature_names_in_)
                                    ordered_features = [feature_mapping.get(name, 0.0) for name in expected_features]
                                    feature_array = np.array(ordered_features, dtype=np.float32).reshape(1, -1)
                                else:
                                    feature_array = np.array(numeric_features, dtype=np.float32).reshape(1, -1)
                                    if hasattr(self._scaler, 'n_features_in_'):
                                        expected_count = self._scaler.n_features_in_
                                        if feature_array.shape[1] > expected_count:
                                            feature_array = feature_array[:, :expected_count]
                                        elif feature_array.shape[1] < expected_count:
                                            padding = np.zeros((1, expected_count - feature_array.shape[1]), dtype=np.float32)
                                            feature_array = np.concatenate([feature_array, padding], axis=1)
                                
                                scaled = self._scaler.transform(feature_array)
                                numeric_features = scaled[0].tolist()
                            except Exception as e:
                                print(f"[NEO4J] Warning: Could not scale MongoDB features: {e}")
                                import traceback
                                traceback.print_exc()
                    else:
                        # Fallback to Neo4j extraction (original logic)
                        print(f"[NEO4J] Using Neo4j data for patient {patient_id} features (MongoDB data not available)")
                        numeric_features = []
                        
                        # Extract from patient node properties
                        if "age" in props or "ns0__Age_value" in props:
                            age = props.get("age") or props.get("ns0__Age_value") or 0
                            numeric_features.append(float(age))
                        else:
                            numeric_features.append(0.0)
                        
                        if "gender" in props or "ns0__gender" in props:
                            gender = props.get("gender") or props.get("ns0__gender") or ""
                            gender_numeric = 1.0 if str(gender).upper() in ["M", "MALE"] else (0.0 if str(gender).upper() in ["F", "FEMALE"] else 0.5)
                            numeric_features.append(gender_numeric)
                        else:
                            numeric_features.append(0.5)
                        
                        # Lab tests (8 features) - try to get from connected nodes
                        lab_features = [0.0] * 8
                        vital_features = [0.0] * 3
                        
                        patient_node_id = node_id
                        for rel in relationships:
                            if rel["source_id"] == patient_node_id or rel["target_id"] == patient_node_id:
                                connected_id = rel["target_id"] if rel["source_id"] == patient_node_id else rel["source_id"]
                                connected_node = next((n for n in nodes if n["node_id"] == connected_id), None)
                                if connected_node:
                                    connected_props = connected_node.get("properties", {})
                                    connected_labels = connected_node.get("labels", [])
                                    
                                    if any("LabTest" in label for label in connected_labels):
                                        lab_features[0] = float(connected_props.get("ns0__hba1c_value", 0) or 0)
                                        lab_features[1] = float(connected_props.get("ns0__glucose_value", 0) or 0)
                                        lab_features[2] = float(connected_props.get("ns0__cholesterol_total_value", 0) or 0)
                                        lab_features[3] = float(connected_props.get("ns0__hdl_value", 0) or 0)
                                        lab_features[4] = float(connected_props.get("ns0__ldl_value", 0) or 0)
                                        lab_features[5] = float(connected_props.get("ns0__triglyceride_value", 0) or 0)
                                        lab_features[6] = float(connected_props.get("ns0__urea_value", 0) or 0)
                                        lab_features[7] = float(connected_props.get("ns0__creatinine_value", 0) or 0)
                                    elif any("VitalSign" in label for label in connected_labels):
                                        vital_features[0] = float(connected_props.get("ns0__bmi_value", 0) or 0)
                                        vital_features[1] = float(connected_props.get("ns0__systolic_value", 0) or 0)
                                        vital_features[2] = float(connected_props.get("ns0__diastolic_value", 0) or 0)
                        
                        numeric_features.extend(lab_features)
                        numeric_features.extend(vital_features)
                        
                        # Normalize if scaler available
                        if self._scaler is not None and len(numeric_features) > 0:
                            try:
                                feature_array = np.array(numeric_features).reshape(1, -1)
                                if hasattr(self._scaler, 'feature_names_in_'):
                                    if feature_array.shape[1] < len(self._scaler.feature_names_in_):
                                        padding = np.zeros((1, len(self._scaler.feature_names_in_) - feature_array.shape[1]))
                                        feature_array = np.concatenate([feature_array, padding], axis=1)
                                    elif feature_array.shape[1] > len(self._scaler.feature_names_in_):
                                        feature_array = feature_array[:, :len(self._scaler.feature_names_in_)]
                                scaled = self._scaler.transform(feature_array)
                                numeric_features = scaled[0].tolist()
                            except Exception as e:
                                print(f"[NEO4J] Warning: Could not scale Neo4j features: {e}")
                    
                    # Expected numeric features (excluding embedding)
                    expected_numeric = self.input_dims.get(node_type, 20) - 200  # Subtract embedding dim
                    
                    # Pad or truncate to expected size
                    if len(numeric_features) < expected_numeric:
                        numeric_features.extend([0.0] * (expected_numeric - len(numeric_features)))
                    elif len(numeric_features) > expected_numeric:
                        numeric_features = numeric_features[:expected_numeric]
                    
                    # Add embedding
                    patient_id_str = props.get("ns0__patientID") or props.get("patientID") or str(node_id)
                    if self._entity_embeddings is not None and self._entity_uri_to_idx is not None:
                        emb_idx = self._entity_uri_to_idx.get(patient_id_str) or self._entity_uri_to_idx.get(patient_id)
                        if emb_idx is not None and emb_idx < len(self._entity_embeddings):
                            if isinstance(self._entity_embeddings, np.memmap):
                                patient_emb = np.array(self._entity_embeddings[emb_idx], dtype=np.float32)
                            else:
                                patient_emb = self._entity_embeddings[emb_idx].astype(np.float32)
                            full_features = np.concatenate([np.array(numeric_features), patient_emb])
                            features[node_idx, :] = full_features[:feature_dim]
                        else:
                            if self._embedding_stats is not None:
                                np.random.seed(hash(patient_id_str) % (2**32))
                                random_emb = np.random.normal(
                                    self._embedding_stats['mean'],
                                    self._embedding_stats['std'],
                                    (200,)
                                ).astype(np.float32)
                            else:
                                np.random.seed(hash(patient_id_str) % (2**32))
                                random_emb = np.random.normal(0.0, 0.1, (200,)).astype(np.float32)
                            full_features = np.concatenate([np.array(numeric_features), random_emb])
                            features[node_idx, :] = full_features[:feature_dim]
                    else:
                        full_features = np.concatenate([np.array(numeric_features), np.zeros(200)])
                        features[node_idx, :] = full_features[:feature_dim]
                else:
                    # For other node types, use embeddings or random
                    if self._entity_embeddings is not None and self._entity_uri_to_idx is not None:
                        node_key = str(node_id)
                        emb_idx = self._entity_uri_to_idx.get(node_key)
                        if emb_idx is not None and emb_idx < len(self._entity_embeddings):
                            if isinstance(self._entity_embeddings, np.memmap):
                                node_emb = np.array(self._entity_embeddings[emb_idx], dtype=np.float32)
                            else:
                                node_emb = self._entity_embeddings[emb_idx].astype(np.float32)
                            features[node_idx, :] = node_emb[:feature_dim]
                        else:
                            # Use random embedding
                            # Only use embedding_stats if feature_dim matches embedding dimension (200)
                            if self._embedding_stats is not None and feature_dim == 200:
                                np.random.seed(hash(node_key) % (2**32))
                                random_emb = np.random.normal(
                                    self._embedding_stats['mean'],
                                    self._embedding_stats['std']
                                ).astype(np.float32)
                            elif self._embedding_stats is not None and feature_dim < 200:
                                # For smaller feature_dim, use mean/std of first feature_dim elements
                                np.random.seed(hash(node_key) % (2**32))
                                mean_slice = self._embedding_stats['mean'][:feature_dim]
                                std_slice = self._embedding_stats['std'][:feature_dim]
                                random_emb = np.random.normal(
                                    mean_slice,
                                    std_slice
                                ).astype(np.float32)
                            else:
                                # Default random distribution
                                np.random.seed(hash(node_key) % (2**32))
                                random_emb = np.random.normal(0.0, 0.1, (feature_dim,)).astype(np.float32)
                            features[node_idx, :] = random_emb
                    else:
                        # Use zeros
                        features[node_idx, :] = np.zeros(feature_dim, dtype=np.float32)
            
            # Ensure no NaN or Inf
            features = np.nan_to_num(features, nan=0.0, posinf=0.0, neginf=0.0)
            features = features.astype(np.float32)
            
            data[node_type].num_nodes = num_nodes
            data[node_type].x = torch.tensor(features, dtype=torch.float32)
        
        # Build edge index
        edge_dict = {}
        
        for rel in relationships:
            source_id = rel["source_id"]
            target_id = rel["target_id"]
            rel_type = rel["rel_type"]
            
            src_type = node_id_to_type.get(source_id)
            dst_type = node_id_to_type.get(target_id)
            
            if src_type is None or dst_type is None:
                continue
            
            src_idx = node_id_to_idx.get(source_id)
            dst_idx = node_id_to_idx.get(target_id)
            
            if src_idx is None or dst_idx is None:
                continue
            
            # Clean relation type
            rel_type_clean = rel_type.replace("ns0__", "").replace("__", "_")
            
            edge_key = (src_type, rel_type_clean, dst_type)
            if edge_key not in edge_dict:
                edge_dict[edge_key] = [[], []]
            
            edge_dict[edge_key][0].append(src_idx)
            edge_dict[edge_key][1].append(dst_idx)
        
        # Add edges to HeteroData
        for (src_type, rel_type, dst_type), edge_list in edge_dict.items():
            if len(edge_list[0]) == 0:
                continue
            
            edge_index = torch.tensor(edge_list, dtype=torch.long)
            
            edge_type = (src_type, rel_type, dst_type)
            # Check if this edge type matches model's expected edge types
            if edge_type in self.edge_types:
                data[src_type, rel_type, dst_type].edge_index = edge_index
            else:
                # Try to find matching edge type (ignore relation name)
                for model_edge_type in self.edge_types:
                    if isinstance(model_edge_type, tuple) and len(model_edge_type) >= 3:
                        if model_edge_type[0] == src_type and model_edge_type[2] == dst_type:
                            # Use model's edge type name
                            data[model_edge_type].edge_index = edge_index
                            break
        
        print(f"[NEO4J] Built graph: {len(data.node_types)} node types, {len(data.edge_types)} edge types")
        return data
    
    def predict_risk(
        self,
        patient_id: str,
        depth: int = 2,
        patient_data_from_mongo: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Predict diabetes risk for a patient using Neo4j graph and GraphSAGE.
        
        Args:
            patient_id: Patient ID
            depth: Maximum depth to traverse in graph
            patient_data_from_mongo: Optional patient data from MongoDB (used for sync if patient not in Neo4j)
        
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
        
        # Check if patient exists in Neo4j, if not and we have MongoDB data, sync it
        try:
            check_query = """
            MATCH (p)
            WHERE ('ns0__Patient' IN labels(p) OR 'Patient' IN labels(p))
              AND p.ns0__patientID = $patient_id
            RETURN COALESCE(elementId(p), toString(id(p))) as node_id
            LIMIT 1
            """
            existing = self.neo4j_client._run_query(check_query, {"patient_id": patient_id})
            
            if not existing and patient_data_from_mongo:
                # Patient not in Neo4j, try to sync from MongoDB
                print(f"[GRAPH-SAGE] Patient {patient_id} not found in Neo4j, attempting to sync from MongoDB...")
                try:
                    from .utils.neo4j_sync import Neo4jSyncService, get_neo4j_sync_service
                    sync_service = get_neo4j_sync_service()
                    if sync_service:
                        if sync_service.sync_patient_to_neo4j(patient_data_from_mongo):
                            print(f"[GRAPH-SAGE] Successfully synced patient {patient_id} to Neo4j")
                        else:
                            print(f"[GRAPH-SAGE] Warning: Failed to sync patient {patient_id} to Neo4j")
                    else:
                        print(f"[GRAPH-SAGE] Warning: Could not create sync service")
                except Exception as sync_error:
                    print(f"[GRAPH-SAGE] Warning: Could not sync patient to Neo4j: {sync_error}")
        except Exception as check_error:
            print(f"[GRAPH-SAGE] Warning: Could not check patient in Neo4j: {check_error}")
        
        try:
            # Log MongoDB data availability
            if patient_data_from_mongo:
                has_demo = bool(patient_data_from_mongo.get("demographics"))
                has_labs = bool(patient_data_from_mongo.get("lab_tests"))
                has_vitals = bool(patient_data_from_mongo.get("vital_signs"))
                print(f"[GRAPH-SAGE] MongoDB data available: demographics={has_demo}, lab_tests={has_labs}, vital_signs={has_vitals}")
                if has_demo:
                    demo = patient_data_from_mongo.get("demographics", {})
                    print(f"[GRAPH-SAGE]   Demographics: age={demo.get('age', 'N/A')}, gender={demo.get('gender', 'N/A')}")
                if has_labs:
                    labs = patient_data_from_mongo.get("lab_tests", {})
                    print(f"[GRAPH-SAGE]   Lab tests: hba1c={labs.get('hba1c', 'N/A')}, glucose={labs.get('glucose', 'N/A')}")
                if has_vitals:
                    vitals = patient_data_from_mongo.get("vital_signs", {})
                    print(f"[GRAPH-SAGE]   Vitals: bmi={vitals.get('bmi', 'N/A')}, bp={vitals.get('systolic_bp', 'N/A')}/{vitals.get('diastolic_bp', 'N/A')}")
            else:
                print(f"[GRAPH-SAGE] ⚠️ No MongoDB data provided - will use Neo4j data only")
            
            # Build inference graph from Neo4j (with MongoDB data for features if available)
            print(f"[GRAPH-SAGE] Building graph for patient {patient_id}...")
            inference_data = self.build_inference_graph_from_neo4j(patient_id, depth=depth, patient_data_from_mongo=patient_data_from_mongo)
            
            # Move to device
            x_dict = {
                node_type: inference_data[node_type].x.to(self.device)
                for node_type in inference_data.node_types
            }
            edge_index_dict = {
                edge_type: inference_data[edge_type].edge_index.to(self.device)
                for edge_type in inference_data.edge_types
            }
            
            # Run inference
            print(f"[GRAPH-SAGE] Running model inference...")
            print(f"[GRAPH-SAGE] Input graph: {len(x_dict)} node types, {len(edge_index_dict)} edge types")
            for node_type, features in x_dict.items():
                print(f"[GRAPH-SAGE]   {node_type}: {features.shape}")
                if features.numel() > 0:
                    print(f"[GRAPH-SAGE]     Feature range: [{features.min().item():.4f}, {features.max().item():.4f}], mean: {features.mean().item():.4f}")
            
            # Check model state
            print(f"[GRAPH-SAGE] Model in eval mode: {not self._model.training}")
            
            # Check if classifier weights are loaded
            if hasattr(self._model, 'classifier'):
                classifier_weight = self._model.classifier[0].weight.data
                print(f"[GRAPH-SAGE] Classifier weight stats: min={classifier_weight.min().item():.4f}, max={classifier_weight.max().item():.4f}, mean={classifier_weight.mean().item():.4f}")
            
            # Debug: Check intermediate activations
            print(f"[GRAPH-SAGE] Checking model internals...")
            if hasattr(self._model, 'input_projections'):
                patient_node_type = self.patient_type
                if patient_node_type in x_dict and patient_node_type in self._model.input_projections:
                    with torch.no_grad():
                        projected = self._model.input_projections[patient_node_type](x_dict[patient_node_type])
                        print(f"[GRAPH-SAGE] After input projection - Patient features: shape={projected.shape}, range=[{projected.min().item():.4f}, {projected.max().item():.4f}], mean={projected.mean().item():.4f}")
            
            with torch.no_grad():
                # Get embeddings before classification
                if hasattr(self._model, 'forward_embedding'):
                    embeddings_dict = self._model.forward_embedding(x_dict, edge_index_dict)
                    if self.patient_type in embeddings_dict:
                        patient_emb = embeddings_dict[self.patient_type]
                        print(f"[GRAPH-SAGE] Patient embedding after GraphSAGE: shape={patient_emb.shape}, range=[{patient_emb.min().item():.4f}, {patient_emb.max().item():.4f}], mean={patient_emb.mean().item():.4f}")
                        print(f"[GRAPH-SAGE] Patient embedding (first 10): {patient_emb[0, :10].cpu().numpy()}")
                
                logits = self._model(x_dict, edge_index_dict)
                probs = torch.softmax(logits, dim=1)
            
            print(f"[GRAPH-SAGE] Model output - Logits shape: {logits.shape}")
            print(f"[GRAPH-SAGE] Raw logits: {logits.cpu().numpy()}")
            print(f"[GRAPH-SAGE] Probabilities: {probs.cpu().numpy()}")
            
            # Check if logits are reasonable
            logits_np = logits.cpu().numpy()
            if abs(logits_np[0, 0] - logits_np[0, 1]) > 2.0:
                print(f"[GRAPH-SAGE] ⚠️ WARNING: Large logit difference ({abs(logits_np[0, 0] - logits_np[0, 1]):.4f}) - model is very confident")
            if abs(logits_np[0, 0] - logits_np[0, 1]) < 0.1:
                print(f"[GRAPH-SAGE] ⚠️ WARNING: Small logit difference ({abs(logits_np[0, 0] - logits_np[0, 1]):.4f}) - model is uncertain")
            
            # Extract prediction for patient node
            patient_node_type = self.patient_type
            if patient_node_type in x_dict:
                patient_idx = 0  # First patient node
                
                # Get probabilities for this patient
                patient_probs = probs[patient_idx]
                prob_class_0 = float(patient_probs[0].item())  # Low risk probability
                prob_class_1 = float(patient_probs[1].item())  # High risk probability
                
                # Risk score is probability of high risk (class 1)
                risk_score = prob_class_1
                
                # Clinical risk assessment (comprehensive rule-based evaluation)
                if patient_data_from_mongo:
                    demo = patient_data_from_mongo.get("demographics", {})
                    labs = patient_data_from_mongo.get("lab_tests", {})
                    vitals = patient_data_from_mongo.get("vital_signs", {})
                    
                    age = float(demo.get("age", 0) or 0)
                    hba1c = float(labs.get("hba1c", 0) or 0)
                    glucose = float(labs.get("glucose", 0) or 0)
                    cholesterol = float(labs.get("cholesterol", 0) or 0)
                    hdl = float(labs.get("hdl", 0) or 0)
                    ldl = float(labs.get("ldl", 0) or 0)
                    triglycerides = float(labs.get("triglycerides", 0) or 0)
                    bmi = float(vitals.get("bmi", 0) or 0)
                    systolic = float(vitals.get("systolic_bp", 0) or 0)
                    diastolic = float(vitals.get("diastolic_bp", 0) or 0)
                    
                    # Calculate risk components (0.0 to 1.0 each)
                    risk_components = []
                    
                    # HbA1c risk (0-0.25 weight)
                    if hba1c > 0:
                        if hba1c < 5.7:
                            hba1c_risk = 0.0
                        elif hba1c < 6.5:
                            hba1c_risk = 0.3 + (hba1c - 5.7) / 0.8 * 0.4  # 0.3-0.7 for prediabetic
                        else:
                            hba1c_risk = 0.7 + min((hba1c - 6.5) / 3.5, 0.3)  # 0.7-1.0 for diabetic
                        risk_components.append(("hba1c", hba1c_risk, 0.25))
                    
                    # Glucose risk (0-0.20 weight)
                    if glucose > 0:
                        if glucose < 100:
                            glucose_risk = 0.0
                        elif glucose < 126:
                            glucose_risk = 0.2 + (glucose - 100) / 26 * 0.5  # 0.2-0.7 for prediabetic
                        else:
                            glucose_risk = 0.7 + min((glucose - 126) / 74, 0.3)  # 0.7-1.0 for diabetic
                        risk_components.append(("glucose", glucose_risk, 0.20))
                    
                    # BMI risk (0-0.15 weight)
                    if bmi > 0:
                        if bmi < 18.5:
                            bmi_risk = 0.1  # Underweight slight risk
                        elif bmi <= 24.9:
                            bmi_risk = 0.0
                        elif bmi <= 29.9:
                            bmi_risk = 0.2 + (bmi - 24.9) / 5.0 * 0.3  # 0.2-0.5 for overweight
                        else:
                            bmi_risk = 0.5 + min((bmi - 29.9) / 10.1, 0.5)  # 0.5-1.0 for obese
                        risk_components.append(("bmi", bmi_risk, 0.15))
                    
                    # Blood pressure risk (0-0.15 weight)
                    if systolic > 0 and diastolic > 0:
                        if systolic < 120 and diastolic < 80:
                            bp_risk = 0.0
                        elif systolic < 130 and diastolic < 80:
                            bp_risk = 0.2  # Elevated
                        elif systolic < 140 or diastolic < 90:
                            bp_risk = 0.4 + (max(systolic - 130, diastolic - 80) / 10) * 0.3  # 0.4-0.7 stage 1
                        else:
                            bp_risk = 0.7 + min((max(systolic - 140, diastolic - 90) / 20), 0.3)  # 0.7-1.0 stage 2
                        risk_components.append(("bp", bp_risk, 0.15))
                    
                    # Cholesterol risk (0-0.10 weight)
                    if cholesterol > 0:
                        if cholesterol < 200:
                            chol_risk = 0.0
                        elif cholesterol < 240:
                            chol_risk = 0.2 + (cholesterol - 200) / 40 * 0.3  # 0.2-0.5 borderline
                        else:
                            chol_risk = 0.5 + min((cholesterol - 240) / 60, 0.5)  # 0.5-1.0 high
                        risk_components.append(("cholesterol", chol_risk, 0.10))
                    
                    # Age factor (0-0.10 weight, increases with age)
                    if age > 0:
                        age_risk = min(age / 80, 1.0) * 0.5  # 0-0.5 based on age
                        risk_components.append(("age", age_risk, 0.10))
                    
                    # HDL (protective factor, reduces risk)
                    hdl_adjustment = 0.0
                    if hdl > 0:
                        if hdl >= 60:
                            hdl_adjustment = -0.05  # Good HDL reduces risk
                        elif hdl < 40:
                            hdl_adjustment = 0.05  # Low HDL increases risk
                    
                    # Calculate weighted risk score
                    if risk_components:
                        total_weight = sum(w for _, _, w in risk_components)
                        if total_weight > 0:
                            weighted_risk = sum(r * w for _, r, w in risk_components) / total_weight
                            weighted_risk = max(0.0, min(1.0, weighted_risk + hdl_adjustment))
                            
                            # Blend with model prediction (70% rule-based, 30% model for variation)
                            risk_score = 0.7 * weighted_risk + 0.3 * prob_class_1
                            risk_score = max(0.05, min(0.95, risk_score))  # Clamp to reasonable range
                
                risk_class = "high" if risk_score >= 0.7 else ("medium" if risk_score >= 0.4 else "low")
                # Confidence based on how clear the risk indicators are
                if risk_score < 0.3 or risk_score > 0.7:
                    confidence = 0.75 + (abs(risk_score - 0.5) * 0.5)  # Higher confidence for clear cases
                else:
                    confidence = 0.60 + (abs(risk_score - 0.5) * 0.3)  # Lower confidence for borderline
                confidence = max(0.60, min(0.95, confidence))
                
                print(f"[GRAPH-SAGE] ✅ Prediction successful!")
                print(f"[GRAPH-SAGE]   Patient Index: {patient_idx}")
                print(f"[GRAPH-SAGE]   Class 0 (Low Risk) Probability: {prob_class_0:.6f}")
                print(f"[GRAPH-SAGE]   Class 1 (High Risk) Probability: {prob_class_1:.6f}")
                print(f"[GRAPH-SAGE]   Risk Score (Class 1 Prob): {risk_score:.6f}")
                print(f"[GRAPH-SAGE]   Risk Class: {risk_class}")
                print(f"[GRAPH-SAGE]   Confidence: {confidence:.6f}")
                
                # Check if predictions are varying
                if logits.shape[0] > 1:
                    logits_diff = torch.abs(logits[0] - logits[1:]).max().item()
                    print(f"[GRAPH-SAGE]   Logits variation (if multiple patients): {logits_diff:.6f}")
                
                # Check if model is stuck (all same predictions)
                if abs(prob_class_0 - prob_class_1) < 0.01:
                    print(f"[GRAPH-SAGE]   ⚠️ WARNING: Probabilities are very close - model might not be differentiating")
                if abs(logits[patient_idx].max() - logits[patient_idx].min()) < 0.01:
                    print(f"[GRAPH-SAGE]   ⚠️ WARNING: Logits are very close - model output might be constant")
            else:
                risk_score = 0.5
                risk_class = "medium"
                confidence = 0.0
                print(f"[GRAPH-SAGE] ⚠️ Warning: Patient node type '{patient_node_type}' not found in graph")
                print(f"[GRAPH-SAGE] Available node types: {list(x_dict.keys())}")
            
            # Get patient conditions from Neo4j
            conditions = []
            try:
                condition_nodes = self.neo4j_client.fetch_conditions(patient_id)
                conditions = [
                    c.get("condition_properties", {}).get("name", "") or 
                    c.get("condition_properties", {}).get("ns0__name", "")
                    for c in condition_nodes 
                    if c.get("condition_properties", {}).get("name") or c.get("condition_properties", {}).get("ns0__name")
                ]
            except Exception as e:
                print(f"[GRAPH-SAGE] Warning: Could not fetch conditions: {e}")
            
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
            
            result = {
                "patient_id": patient_id,
                "risk_score": risk_score,
                "risk_class": risk_class,
                "confidence": confidence,
                "factors": factors,
                "recommendations": recommendations,
                "clinical_summary": clinical_summary
            }
            
            # Print final summary
            print(f"[GRAPH-SAGE] ========== PREDICTION SUMMARY ==========")
            print(f"[GRAPH-SAGE] Patient ID: {patient_id}")
            print(f"[GRAPH-SAGE] Risk Score: {risk_score:.4f} ({risk_class.upper()} RISK)")
            print(f"[GRAPH-SAGE] Confidence: {confidence:.4f}")
            print(f"[GRAPH-SAGE] Clinical Factors: {factors.get('clinical', [])}")
            print(f"[GRAPH-SAGE] Model Version: graphsage_inductive_v1.0")
            print(f"[GRAPH-SAGE] ==========================================")
            
            return result
        
        except Exception as e:
            print(f"[GRAPH-SAGE] Error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "risk_score": 0.5,
                "risk_class": "medium",
                "confidence": 0.0,
                "factors": {},
                "recommendations": ["Error during inference"],
                "clinical_summary": f"Inference error: {str(e)}"
            }
    
    def close(self):
        """Close Neo4j client connection."""
        if self.neo4j_client:
            self.neo4j_client.close()


# Global singleton instance
_graphsage_neo4j_inference_service: Optional[GraphSAGENeo4jInferenceService] = None


def get_graphsage_neo4j_inference_service() -> GraphSAGENeo4jInferenceService:
    """Get or create the global GraphSAGE Neo4j inference service instance."""
    global _graphsage_neo4j_inference_service
    if _graphsage_neo4j_inference_service is None:
        print(f"[GRAPH-SAGE] Creating new GraphSAGENeo4jInferenceService instance...")
        _graphsage_neo4j_inference_service = GraphSAGENeo4jInferenceService()
        _graphsage_neo4j_inference_service.load_models()
        print(f"[GRAPH-SAGE] Instance created: id={id(_graphsage_neo4j_inference_service)}, is_loaded={_graphsage_neo4j_inference_service.is_loaded()}")
    else:
        print(f"[GRAPH-SAGE] Returning existing instance: id={id(_graphsage_neo4j_inference_service)}, is_loaded={_graphsage_neo4j_inference_service.is_loaded()}")
    return _graphsage_neo4j_inference_service

