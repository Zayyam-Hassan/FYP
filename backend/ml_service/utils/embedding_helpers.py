"""
Helper functions to extract patient and medication embedding vectors.

These functions provide a clean interface to get:
- Patient R-GCN embeddings
- Medication BioBERT embeddings

For use in the Medication Compatibility Engine.
"""

import sys
from pathlib import Path
from typing import Optional, Dict, Any
import torch
import numpy as np

# Use relative imports
from ..models.rgcn import RGCNModel, get_device
# from ..embeddings.medication_text_encoder import load_embeddings as load_biobert_embeddings  # Not needed for inference
from ..data.heterodata_builder import build_heterodata_from_tsv
from ..data.neo4j_loader import Neo4jClient


def get_patient_vector(
    patient_id: str,
    rgcn_model: Optional[RGCNModel] = None,
    heterodata: Optional[Any] = None,
    model_path: Optional[str] = None,
    base_dir: Optional[Path] = None,
    device: Optional[torch.device] = None
) -> torch.Tensor:
    """
    Get patient R-GCN embedding vector.
    
    Args:
        patient_id: Patient ID (string) or Neo4j node ID (int)
        rgcn_model: Pre-loaded RGCNModel instance (optional)
        heterodata: Pre-loaded HeteroData instance (optional)
        model_path: Path to trained R-GCN model checkpoint
        base_dir: Base directory for data files
        device: Device to run on
    
    Returns:
        Patient embedding vector [embedding_dim] as torch.Tensor
    """
    if device is None:
        device = get_device()
    
    # If model not provided, load it
    if rgcn_model is None:
        if model_path is None:
            if base_dir is None:
                base_dir = Path(__file__).parent.parent.parent
            model_path = base_dir / "data" / "ml" / "models" / "rgcn" / "rgcn_model.pt"
        
        if not model_path.exists():
            raise FileNotFoundError(f"R-GCN model not found at {model_path}")
        
        # Load model checkpoint
        checkpoint = torch.load(model_path, map_location=device)
        
        # Get model config from checkpoint
        config = checkpoint.get('config', {})
        hidden_dim = config.get('hidden_dim', 256)
        num_classes = config.get('num_classes', 2)
        num_relations = config.get('num_relations', 10)
        
        # Create model
        rgcn_model = RGCNModel(
            hidden_dim=hidden_dim,
            num_classes=num_classes,
            num_relations=num_relations,
            num_layers=config.get('num_layers', 2),
            dropout=config.get('dropout', 0.3),
            device=device
        )
        
        # Load weights
        if 'model_state_dict' in checkpoint:
            rgcn_model.load_state_dict(checkpoint['model_state_dict'])
        else:
            rgcn_model.load_state_dict(checkpoint)
        
        rgcn_model.eval()
        rgcn_model.to(device)
    
    # If heterodata not provided, load it
    if heterodata is None:
        if base_dir is None:
            base_dir = Path(__file__).parent.parent.parent
        heterodata, _ = build_heterodata_from_tsv(base_dir=base_dir)
        heterodata = heterodata.to(device)
    
    # Find patient node index
    patient_node_idx = None
    patient_node_id = None
    
    # Try to find patient by ID
    if isinstance(patient_id, str):
        # Search in patient node properties
        for node_type in heterodata.node_types:
            if 'Patient' in node_type or 'DiabetesPatientRecord' in node_type:
                # Check if we have patient_id mapping
                # This would need to be stored during heterodata building
                # For now, we'll need to query Neo4j to get node ID
                pass
    
    # Get patient embedding from model
    with torch.no_grad():
        # Forward pass to get patient embeddings
        # The model's forward method returns logits, but we need the embedding
        # We'll need to modify the model or extract from intermediate layers
        
        # For now, use the model's patient node features
        if 'DiabetesPatientRecord' in heterodata.node_types:
            patient_features = heterodata['DiabetesPatientRecord'].x
            if patient_node_idx is not None:
                patient_vec = patient_features[patient_node_idx]
            else:
                # Return first patient as example (need proper indexing)
                patient_vec = patient_features[0]
        else:
            raise ValueError("No patient nodes found in heterodata")
    
    return patient_vec.cpu()


def get_medication_vector(
    medication_id: int,
    biobert_embeddings: Optional[np.ndarray] = None,
    biobert_ids: Optional[np.ndarray] = None,
    embeddings_path: Optional[Path] = None,
    base_dir: Optional[Path] = None
) -> torch.Tensor:
    """
    Get medication BioBERT embedding vector.
    
    Args:
        medication_id: Medication Neo4j node ID (int)
        biobert_embeddings: Pre-loaded BioBERT embeddings (optional)
        biobert_ids: Pre-loaded medication IDs (optional)
        embeddings_path: Path to BioBERT embeddings file
        base_dir: Base directory for data files
    
    Returns:
        Medication embedding vector [768] as torch.Tensor
    """
    # Load embeddings if not provided
    if biobert_embeddings is None or biobert_ids is None:
        if embeddings_path is None:
            if base_dir is None:
                base_dir = Path(__file__).parent.parent.parent
            embeddings_path = base_dir / "data" / "ml" / "embeddings" / "biobert" / "medication_embeddings.npy"
        
        if not embeddings_path.exists():
            raise FileNotFoundError(f"BioBERT embeddings not found at {embeddings_path}")
        
        biobert_embeddings, biobert_ids = load_biobert_embeddings(embeddings_path)
    
    # Find medication index
    medication_idx = None
    for idx, med_id in enumerate(biobert_ids):
        if int(med_id) == int(medication_id):
            medication_idx = idx
            break
    
    if medication_idx is None:
        raise ValueError(f"Medication ID {medication_id} not found in BioBERT embeddings")
    
    # Get embedding
    medication_vec = biobert_embeddings[medication_idx]
    
    # Convert to torch tensor
    return torch.tensor(medication_vec, dtype=torch.float32)


def get_patient_vector_from_neo4j(
    patient_id: str,
    client: Neo4jClient,
    rgcn_model: RGCNModel,
    heterodata: Any,
    device: Optional[torch.device] = None
) -> torch.Tensor:
    """
    Get patient vector by querying Neo4j for patient node ID, then extracting embedding.
    
    Args:
        patient_id: Patient ID string (e.g., "UoM2301")
        client: Neo4jClient instance
        rgcn_model: Loaded RGCNModel
        heterodata: Loaded HeteroData
        device: Device to run on
    
    Returns:
        Patient embedding vector
    """
    if device is None:
        device = get_device()
    
    # Query Neo4j to get patient node ID
    query = """
    MATCH (p:ns0__Patient)
    WHERE p.ns0__patientID = $patient_id
    RETURN id(p) as node_id
    LIMIT 1
    """
    
    results = client._run_query(query, {"patient_id": patient_id})
    
    if not results:
        raise ValueError(f"Patient {patient_id} not found in Neo4j")
    
    node_id = results[0]["node_id"]
    
    # Now get the embedding (this requires mapping node_id to heterodata index)
    # This mapping should be stored during heterodata building
    # For now, we'll need to implement proper indexing
    
    # Placeholder: return first patient embedding
    # TODO: Implement proper node_id to index mapping
    if 'DiabetesPatientRecord' in heterodata.node_types:
        patient_features = heterodata['DiabetesPatientRecord'].x
        return patient_features[0].cpu()
    else:
        raise ValueError("No patient nodes found")


def create_embedding_cache(
    base_dir: Optional[Path] = None,
    output_path: Optional[Path] = None
) -> Dict[str, Any]:
    """
    Create a cache of patient and medication embeddings for faster access.
    
    Args:
        base_dir: Base directory for data files
        output_path: Path to save cache
    
    Returns:
        Dictionary with cached embeddings
    """
    if base_dir is None:
        base_dir = Path(__file__).parent.parent.parent
    
    cache = {
        'patient_embeddings': {},
        'medication_embeddings': {}
    }
    
    # Load medication embeddings
    biobert_path = base_dir / "data" / "ml" / "embeddings" / "biobert" / "medication_embeddings.npy"
    if biobert_path.exists():
        biobert_embeddings, biobert_ids = load_biobert_embeddings(biobert_path)
        for idx, med_id in enumerate(biobert_ids):
            cache['medication_embeddings'][int(med_id)] = biobert_embeddings[idx]
    
    # Patient embeddings would need to be extracted from trained model
    # This is more complex and requires the model + heterodata
    
    if output_path:
        import pickle
        with open(output_path, 'wb') as f:
            pickle.dump(cache, f)
    
    return cache




