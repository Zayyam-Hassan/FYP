"""
Neo4j-based Inference Module for HealthSage ML Service

This module uses Neo4j for graph-based inference:
- Queries Neo4j for patient subgraphs
- Builds HeteroData from Neo4j query results
- Generates predictions using graph structure
"""

from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
import numpy as np
import torch
import torch.nn.functional as F
import pickle
import json
from torch_geometric.data import HeteroData

# Use relative imports
from .models.rgcn import RGCNModel, get_device
from .data.neo4j_loader import Neo4jClient, create_neo4j_client
from .utils.config import get_neo4j_config, load_ml_config


class Neo4jInferenceService:
    """
    Neo4j-based ML Inference service for risk prediction.
    
    Uses Neo4j to query patient subgraphs and build inference graphs.
    """
    
    def __init__(
        self,
        artifacts_dir: Optional[Path] = None,
        neo4j_client: Optional[Neo4jClient] = None,
        model_path: Optional[Path] = None
    ):
        """
        Initialize Neo4j-based inference service.
        
        Args:
            artifacts_dir: Path to artifacts directory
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
            model_path = self.artifacts_dir / "models" / "rgcn" / "rgcn_model.pt"
            if not model_path.exists():
                model_path = self.artifacts_dir / "models" / "rgcn" / "rgcn" / "rgcn_model.pt"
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
        
        print(f"Neo4j Inference Service initialized (device: {self.device})")
    
    def is_loaded(self) -> bool:
        """Check if models are loaded and ready for inference."""
        return self._model is not None and self._scaler is not None
    
    def load_models(self) -> None:
        """Load all required models and artifacts."""
        print("Loading ML models and artifacts for Neo4j inference...")
        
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
        
        # Load R-GCN model
        if self.model_path.exists():
            print("  Loading model checkpoint...")
            checkpoint = torch.load(self.model_path, map_location=self.device, weights_only=False)
            
            # Extract model structure
            if isinstance(checkpoint, dict) and "node_types" in checkpoint:
                self.node_types = checkpoint["node_types"]
            else:
                self.node_types = [
                    "Resource", "Demographics", "DiabetesPatientRecord",
                    "LabTest", "VitalSign", "Medication"
                ]
            
            if isinstance(checkpoint, dict) and "edge_types" in checkpoint:
                saved_edge_types = checkpoint["edge_types"]
                if saved_edge_types and isinstance(saved_edge_types[0], str):
                    self.edge_types = []
                    for edge_str in saved_edge_types:
                        edge_str = edge_str.strip("<>")
                        parts = edge_str.split("___")
                        if len(parts) == 3:
                            self.edge_types.append((parts[0], parts[1], parts[2]))
                else:
                    self.edge_types = saved_edge_types
            else:
                self.edge_types = [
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
            
            # Determine input dimensions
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
            
            unique_relations = set()
            for edge_type in self.edge_types:
                if isinstance(edge_type, tuple) and len(edge_type) >= 2:
                    unique_relations.add(edge_type[1])
            num_relations = len(unique_relations) if unique_relations else 10
            
            print(f"  Model structure: {len(self.node_types)} node types, {len(self.edge_types)} edge types, {num_relations} relations")
            
            # Create model
            self._model = RGCNModel(
                node_types=self.node_types,
                edge_types=self.edge_types,
                hidden_dim=128,
                num_layers=2,
                num_relations=num_relations,
                num_classes=2,
                dropout=0.5,
                use_hetero_conv=True,
                input_dims=self.input_dims,
                device=self.device
            )
            
            # Load weights
            if isinstance(checkpoint, dict) and "model_state_dict" in checkpoint:
                state_dict = checkpoint["model_state_dict"]
            else:
                state_dict = checkpoint
            
            model_state_dict = self._model.state_dict()
            matched_state_dict = {}
            
            import re
            for ckpt_key, ckpt_value in state_dict.items():
                if ckpt_key in model_state_dict:
                    if model_state_dict[ckpt_key].shape == ckpt_value.shape:
                        matched_state_dict[ckpt_key] = ckpt_value
                else:
                    pattern = r'<([^>]+)>'
                    def replace_edge(match):
                        edge_str = match.group(1)
                        parts = edge_str.split("___")
                        if len(parts) == 3:
                            return f"({parts[0]}, {parts[1]}, {parts[2]})"
                        return match.group(0)
                    
                    converted_key = re.sub(pattern, replace_edge, ckpt_key)
                    if converted_key in model_state_dict:
                        if model_state_dict[converted_key].shape == ckpt_value.shape:
                            matched_state_dict[converted_key] = ckpt_value
            
            if matched_state_dict:
                model_state_dict.update(matched_state_dict)
                self._model.load_state_dict(model_state_dict, strict=False)
                print(f"  ✓ Model loaded successfully")
            
            self._model.eval()
        else:
            print(f"  WARNING: Model file not found at {self.model_path}")
        
        print("✓ All models loaded for Neo4j inference")
    
    def build_inference_graph_from_neo4j(
        self,
        patient_id: str,
        depth: int = 2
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
        nodes, relationships = self.neo4j_client.fetch_full_patient_subgraph(
            patient_id, depth=depth
        )
        
        if len(nodes) == 0:
            raise ValueError(f"Patient {patient_id} not found in Neo4j")
        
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
            feature_dim = self.input_dims.get(node_type, 200)
            features = np.zeros((num_nodes, feature_dim), dtype=np.float32)
            
            # Extract features for each node
            for node_id in node_ids:
                node_idx = node_id_to_idx[node_id]
                node_data = next((n for n in nodes if n["node_id"] == node_id), None)
                if node_data is None:
                    continue
                
                props = node_data.get("properties", {})
                
                # For patient nodes, extract numeric features
                if node_type == self.patient_type:
                    numeric_features = []
                    # Extract from demographics, lab_tests, vital_signs
                    if "age" in props:
                        numeric_features.append(float(props.get("age", 0)))
                    if "gender" in props:
                        gender = props.get("gender", "")
                        gender_numeric = 1.0 if gender.upper() in ["M", "MALE"] else (0.0 if gender.upper() in ["F", "FEMALE"] else 0.5)
                        numeric_features.append(gender_numeric)
                    
                    # Lab test features (from LabTest nodes connected to patient)
                    # These will be handled via graph structure
                    
                    # Pad or use embedding
                    if len(numeric_features) > 0:
                        if len(numeric_features) >= feature_dim:
                            features[node_idx, :] = np.array(numeric_features[:feature_dim])
                        else:
                            features[node_idx, :len(numeric_features)] = np.array(numeric_features)
                    
                    # Add embedding if available
                    if self._entity_embeddings is not None and self._entity_uri_to_idx is not None:
                        emb_idx = self._entity_uri_to_idx.get(patient_id)
                        if emb_idx is not None and emb_idx < len(self._entity_embeddings):
                            if isinstance(self._entity_embeddings, np.memmap):
                                patient_emb = np.array(self._entity_embeddings[emb_idx], dtype=np.float32)
                            else:
                                patient_emb = self._entity_embeddings[emb_idx].astype(np.float32)
                            # Concatenate with numeric features
                            if len(numeric_features) < feature_dim - 200:
                                features[node_idx, len(numeric_features):len(numeric_features)+200] = patient_emb
                else:
                    # For other node types, use embeddings or random
                    if self._entity_embeddings is not None and self._entity_uri_to_idx is not None:
                        # Try to find embedding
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
                            if self._embedding_stats is not None:
                                np.random.seed(hash(node_key) % (2**32))
                                random_emb = np.random.normal(
                                    self._embedding_stats['mean'],
                                    self._embedding_stats['std'],
                                    (feature_dim,)
                                ).astype(np.float32)
                            else:
                                np.random.seed(hash(node_key) % (2**32))
                                random_emb = np.random.normal(0.0, 0.1, (feature_dim,)).astype(np.float32)
                            features[node_idx, :] = random_emb
            
            # Normalize patient features if scaler available
            if node_type == self.patient_type and self._scaler is not None:
                try:
                    # Extract numeric part for scaling
                    numeric_part = features[:, :len(self._scaler.feature_names_in_)] if hasattr(self._scaler, 'feature_names_in_') else features[:, :13]
                    scaled_numeric = self._scaler.transform(numeric_part)
                    features[:, :scaled_numeric.shape[1]] = scaled_numeric
                except:
                    pass
            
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
            if edge_type in self.edge_types:
                data[src_type, rel_type, dst_type].edge_index = edge_index
                
                # Add reverse edge if exists
                rev_rel_type = f"REV_{rel_type}"
                rev_edge_type = (dst_type, rev_rel_type, src_type)
                if rev_edge_type in self.edge_types:
                    reverse_edge_index = edge_index.flip(0)
                    data[dst_type, rev_rel_type, src_type].edge_index = reverse_edge_index
        
        return data
    
    def predict_risk(
        self,
        patient_id: str,
        depth: int = 2
    ) -> Dict[str, Any]:
        """
        Predict diabetes risk for a patient using Neo4j graph.
        
        Args:
            patient_id: Patient ID
            depth: Maximum depth to traverse in graph
        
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
        
        try:
            # Build inference graph from Neo4j
            print(f"[NEO4J-INFERENCE] Building graph for patient {patient_id}...")
            inference_data = self.build_inference_graph_from_neo4j(patient_id, depth=depth)
            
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
            print(f"[NEO4J-INFERENCE] Running model inference...")
            with torch.no_grad():
                logits = self._model(x_dict, edge_index_dict)
                probs = torch.softmax(logits, dim=1)
            
            # Extract prediction for patient node
            patient_node_type = self.patient_type
            if patient_node_type in x_dict:
                patient_idx = 0  # First patient node
                risk_score = float(probs[patient_idx][1].item())
                risk_class = "high" if risk_score >= 0.7 else ("medium" if risk_score >= 0.4 else "low")
                confidence = float(torch.max(probs[patient_idx]).item())
            else:
                risk_score = 0.5
                risk_class = "medium"
                confidence = 0.0
            
            # Get patient conditions from Neo4j
            conditions = []
            try:
                condition_nodes = self.neo4j_client.fetch_conditions(patient_id)
                conditions = [c.get("condition_properties", {}).get("name", "") for c in condition_nodes if c.get("condition_properties", {}).get("name")]
            except:
                pass
            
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
        
        except Exception as e:
            print(f"[NEO4J-INFERENCE] Error: {e}")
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
_neo4j_inference_service: Optional[Neo4jInferenceService] = None


def get_neo4j_inference_service() -> Neo4jInferenceService:
    """Get or create the global Neo4j inference service instance."""
    global _neo4j_inference_service
    if _neo4j_inference_service is None:
        print(f"[NEO4J-INFERENCE] Creating new Neo4jInferenceService instance...")
        _neo4j_inference_service = Neo4jInferenceService()
        _neo4j_inference_service.load_models()
        print(f"[NEO4J-INFERENCE] Instance created: id={id(_neo4j_inference_service)}, is_loaded={_neo4j_inference_service.is_loaded()}")
    else:
        print(f"[NEO4J-INFERENCE] Returning existing instance: id={id(_neo4j_inference_service)}, is_loaded={_neo4j_inference_service.is_loaded()}")
    return _neo4j_inference_service


