"""
Helper functions to load InductiveHeteroSAGE model for testing
"""
import sys
from pathlib import Path
import torch
import json

# Add backend to path
backend_dir = Path(__file__).parent.parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from ml_service.models.inductive_sage import InductiveHeteroSAGE, get_device


def load_inductive_sage_model(artifacts_dir: Path):
    """
    Load InductiveHeteroSAGE model from checkpoint.
    
    Args:
        artifacts_dir: Path to artifacts directory
    
    Returns:
        Tuple of (model, node_types, edge_types, input_dims)
    """
    model_path = artifacts_dir / "models" / "inductive_sage" / "inductive_sage_model.pt"
    
    if not model_path.exists():
        raise FileNotFoundError(f"InductiveHeteroSAGE model not found: {model_path}")
    
    # Load checkpoint
    checkpoint = torch.load(model_path, map_location=get_device(), weights_only=False)
    
    # Extract model structure from checkpoint
    if isinstance(checkpoint, dict):
        node_types = checkpoint.get("node_types", [
            "Resource",
            "Demographics",
            "DiabetesPatientRecord",
            "LabTest",
            "VitalSign",
            "Medication"
        ])
        
        edge_types = checkpoint.get("edge_types", [
            ("DiabetesPatientRecord", "hasDemographics", "Demographics"),
            ("DiabetesPatientRecord", "hasLabTest", "LabTest"),
            ("DiabetesPatientRecord", "hasVitalSign", "VitalSign"),
            ("DiabetesPatientRecord", "hasMedication", "Medication"),
            ("DiabetesPatientRecord", "hasCondition", "Resource"),
        ])
        
        input_dims = checkpoint.get("input_dims", {
            "DiabetesPatientRecord": 212,
            "Demographics": 200,
            "LabTest": 200,
            "VitalSign": 200,
            "Medication": 768,
            "Resource": 200,
        })
        
        hidden_dim = checkpoint.get("hidden_dim", 128)
        num_layers = checkpoint.get("num_layers", 2)
        num_classes = checkpoint.get("num_classes", 2)
        dropout = checkpoint.get("dropout", 0.5)
        
        # Create model
        model = InductiveHeteroSAGE(
            node_types=node_types,
            edge_types=edge_types,
            hidden_dim=hidden_dim,
            num_layers=num_layers,
            num_classes=num_classes,
            dropout=dropout,
            input_dims=input_dims,
            device=get_device()
        )
        
        # Load state dict
        if "model_state_dict" in checkpoint:
            model.load_state_dict(checkpoint["model_state_dict"], strict=False)
        elif "state_dict" in checkpoint:
            model.load_state_dict(checkpoint["state_dict"], strict=False)
        
        model.eval()
        
        return model, node_types, edge_types, input_dims
    else:
        raise ValueError("Checkpoint format not recognized")


