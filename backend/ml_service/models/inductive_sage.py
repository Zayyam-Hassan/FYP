"""
Inductive Heterogeneous GraphSAGE Model for Diabetes Risk Classification.

This model is fully inductive - it can generate embeddings for unseen patients
at inference time without requiring retraining.

Features:
- Heterogeneous GraphSAGE using PyTorch Geometric
- Supports multiple node and relation types
- Accepts numeric clinical features as node features
- Generates embeddings that can be used for classification
- Fully GPU-accelerated and scalable to 1.2M+ nodes
"""

from typing import Dict, Optional, Tuple, Any, List
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import HeteroConv, SAGEConv, Linear
from torch_geometric.data import HeteroData


DEBUG_INDUCTIVE = False


def get_device() -> torch.device:
    """Get the best available device (CUDA if available, else CPU)."""
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


class InductiveHeteroSAGE(nn.Module):
    """
    Inductive Heterogeneous GraphSAGE for diabetes risk classification.
    
    This model can generate embeddings for new/unseen patients by aggregating
    information from their neighbors in the graph. No retraining required.
    
    Architecture:
    1. Input projection layers for each node type (to handle different feature dims)
    2. Multiple layers of Heterogeneous GraphSAGE convolution
    3. Final classifier head for patient nodes
    
    Key properties:
    - Inductive: Can handle unseen nodes at inference time
    - Heterogeneous: Supports multiple node and edge types
    - Scalable: Memory efficient for large graphs (1.2M+ nodes)
    """
    
    def __init__(
        self,
        node_types: List[str],
        edge_types: List[Tuple[str, str, str]],
        hidden_dim: int = 128,
        num_layers: int = 2,
        num_classes: int = 2,
        dropout: float = 0.5,
        input_dims: Optional[Dict[str, int]] = None,
        patient_type: Optional[str] = None,
        device: Optional[torch.device] = None,
    ):
        """
        Initialize Inductive Heterogeneous GraphSAGE model.
        
        Args:
            node_types: List of node type names (e.g., ['Patient', 'LabTest', 'VitalSign'])
            edge_types: List of edge type tuples (src_type, rel_type, dst_type)
            hidden_dim: Hidden dimension size (default: 128)
            num_layers: Number of GraphSAGE layers (default: 2)
            num_classes: Number of output classes (default: 2 for binary classification)
            dropout: Dropout probability (default: 0.5)
            input_dims: Dictionary mapping node type to input feature dimension
            patient_type: Name of patient node type (auto-detected if None)
            device: Device to run on (auto-detected if None)
        """
        super().__init__()
        
        self.node_types = node_types
        self.edge_types = edge_types
        self.hidden_dim = hidden_dim
        self.num_layers = num_layers
        self.num_classes = num_classes
        self.dropout = dropout
        self.input_dims = input_dims or {}
        self.device = device if device is not None else get_device()
        
        # Auto-detect patient type if not provided
        if patient_type is None:
            for node_type in node_types:
                if "patient" in node_type.lower():
                    patient_type = node_type
                    break
            if patient_type is None and len(node_types) > 0:
                patient_type = node_types[0]  # Default to first type
        
        self.patient_type = patient_type
        
        # Build model layers
        self._build_model()
        
        # Move to device
        self.to(self.device)
        
        if DEBUG_INDUCTIVE:
            print(f"Initialized InductiveHeteroSAGE:")
            print(f"  Node types: {node_types}")
            print(f"  Edge types: {len(edge_types)} types")
            print(f"  Hidden dim: {hidden_dim}")
            print(f"  Layers: {num_layers}")
            print(f"  Patient type: {patient_type}")
            print(f"  Device: {self.device}")
    
    def _build_model(self):
        """Build the model architecture."""
        # Input projection layers: map different node types to same hidden_dim
        self.input_projections = nn.ModuleDict()
        
        for node_type in self.node_types:
            in_dim = self.input_dims.get(node_type, self.hidden_dim)
            if in_dim != self.hidden_dim:
                self.input_projections[node_type] = nn.Sequential(
                    nn.Linear(in_dim, self.hidden_dim),
                    nn.ReLU(),
                    nn.Dropout(self.dropout)
                )
            else:
                # Identity projection (no-op, but keeps interface consistent)
                self.input_projections[node_type] = nn.Identity()
        
        # Build GraphSAGE layers
        self.convs = nn.ModuleList()
        
        for layer_idx in range(self.num_layers):
            conv_dict = {}
            
            # Create SAGEConv for each edge type
            for edge_type in self.edge_types:
                if len(edge_type) != 3:
                    continue
                
                src_type, rel_type, dst_type = edge_type
                
                # Each edge type gets its own SAGEConv
                # Input and output are both hidden_dim (after first projection)
                # SAGEConv for message passing
                conv_dict[edge_type] = SAGEConv(
                    in_channels=(-1, -1),  # Allow different input dims for src/dst
                    out_channels=self.hidden_dim,
                    aggr='mean',  # Aggregation method
                    normalize=True,  # L2 normalize features
                    bias=True,
                )
            
            # Create HeteroConv that aggregates messages from all edge types
            if conv_dict:
                hetero_conv = HeteroConv(conv_dict, aggr='mean')
                self.convs.append(hetero_conv)
        
        # Enhanced classifier head: 2-layer MLP for better classification
        self.classifier = nn.Sequential(
            nn.Linear(self.hidden_dim, self.hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(self.dropout),
            nn.Linear(self.hidden_dim // 2, self.num_classes)
        )
        
        # Embedding extractor (for inference - gets patient embeddings)
        # This is just the conv layers without the classifier
        # Can be accessed via forward_embedding() method
    
    def forward(
        self,
        x_dict: Dict[str, torch.Tensor],
        edge_index_dict: Dict[Tuple[str, str, str], torch.Tensor],
    ) -> torch.Tensor:
        """
        Forward pass: generate embeddings and classify patient nodes.
        
        This method is used during training and evaluation.
        For inference on unseen patients, use forward_embedding() then classify.
        
        Args:
            x_dict: Dictionary mapping node type to node features
            edge_index_dict: Dictionary mapping edge type to edge index tensor
        
        Returns:
            Logits tensor for patient nodes [num_patients, num_classes]
        """
        # Project inputs to hidden_dim
        x_dict = {k: self.input_projections[k](v) for k, v in x_dict.items()}
        
        # Apply GraphSAGE layers
        for i, conv in enumerate(self.convs):
            # HeteroConv handles message passing across all edge types
            x_dict = conv(x_dict, edge_index_dict)
            
            # Apply activation and dropout (except last layer)
            if i < len(self.convs) - 1:
                x_dict = {k: F.relu(v) for k, v in x_dict.items()}
                x_dict = {
                    k: F.dropout(v, p=self.dropout, training=self.training)
                    for k, v in x_dict.items()
                }
        
        # Extract patient node embeddings and classify
        if self.patient_type not in x_dict:
            raise ValueError(
                f"Patient type '{self.patient_type}' not found in x_dict. "
                f"Available types: {list(x_dict.keys())}"
            )
        
        patient_embeddings = x_dict[self.patient_type]
        logits = self.classifier(patient_embeddings)
        
        return logits
    
    def forward_embedding(
        self,
        x_dict: Dict[str, torch.Tensor],
        edge_index_dict: Dict[Tuple[str, str, str], torch.Tensor],
    ) -> Dict[str, torch.Tensor]:
        """
        Forward pass that returns node embeddings (no classification).
        
        This is used during inference to get embeddings for unseen patients.
        The embeddings can then be classified separately or used for other tasks.
        
        Args:
            x_dict: Dictionary mapping node type to node features
            edge_index_dict: Dictionary mapping edge type to edge index tensor
        
        Returns:
            Dictionary mapping node type to node embeddings
        """
        # Project inputs to hidden_dim
        x_dict = {k: self.input_projections[k](v) for k, v in x_dict.items()}
        
        # Apply GraphSAGE layers
        for i, conv in enumerate(self.convs):
            x_dict = conv(x_dict, edge_index_dict)
            
            if i < len(self.convs) - 1:
                x_dict = {k: F.relu(v) for k, v in x_dict.items()}
                x_dict = {
                    k: F.dropout(v, p=self.dropout, training=self.training)
                    for k, v in x_dict.items()
                }
        
        return x_dict
    
    def get_patient_embedding(
        self,
        x_dict: Dict[str, torch.Tensor],
        edge_index_dict: Dict[Tuple[str, str, str], torch.Tensor],
    ) -> torch.Tensor:
        """
        Get embeddings for patient nodes only.
        
        Convenience method for inference - extracts patient embeddings.
        
        Args:
            x_dict: Dictionary mapping node type to node features
            edge_index_dict: Dictionary mapping edge type to edge index tensor
        
        Returns:
            Patient node embeddings [num_patients, hidden_dim]
        """
        embeddings_dict = self.forward_embedding(x_dict, edge_index_dict)
        
        if self.patient_type not in embeddings_dict:
            raise ValueError(
                f"Patient type '{self.patient_type}' not found. "
                f"Available types: {list(embeddings_dict.keys())}"
            )
        
        return embeddings_dict[self.patient_type]
    
    def predict(
        self,
        x_dict: Dict[str, torch.Tensor],
        edge_index_dict: Dict[Tuple[str, str, str], torch.Tensor],
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Generate predictions (probabilities and class labels) for patient nodes.
        
        Args:
            x_dict: Dictionary mapping node type to node features
            edge_index_dict: Dictionary mapping edge type to edge index tensor
        
        Returns:
            Tuple of (probabilities [num_patients, num_classes], 
                     predicted_labels [num_patients])
        """
        self.eval()
        with torch.no_grad():
            logits = self.forward(x_dict, edge_index_dict)
            probs = F.softmax(logits, dim=1)
            preds = torch.argmax(probs, dim=1)
        return probs, preds
    
    def predict_from_embedding(
        self,
        patient_embeddings: torch.Tensor,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Generate predictions from pre-computed patient embeddings.
        
        Useful for inference when embeddings are already computed.
        
        Args:
            patient_embeddings: Patient node embeddings [num_patients, hidden_dim]
        
        Returns:
            Tuple of (probabilities, predicted_labels)
        """
        self.eval()
        with torch.no_grad():
            logits = self.classifier(patient_embeddings)
            probs = F.softmax(logits, dim=1)
            preds = torch.argmax(probs, dim=1)
        return probs, preds

