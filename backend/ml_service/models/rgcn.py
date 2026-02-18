"""
R-GCN Model for Diabetes Risk Classification with GPU Support.

A6: Define R-GCN Model
- Uses RGCNConv or HeteroConv for multi-relational edges
- Forward returns logits for patient nodes
- Node features include numeric clinical features, DistMult KG embeddings, and BioBERT medication embeddings
- Fully GPU-accelerated
"""

from typing import Dict, Optional, Tuple, Any

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import RGCNConv, HeteroConv, Linear
from torch_geometric.data import HeteroData


DEBUG_RGCN = False


def get_device() -> torch.device:
    """Get the best available device (CUDA if available, else CPU)."""
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


class RGCNConvWrapper(nn.Module):
    """
    Wrapper for RGCNConv to properly handle edge_type in HeteroConv.
    Supports both tensor and tuple (x_src, x_dst) inputs.
    GPU-optimized.
    """
    def __init__(
        self,
        in_channels: int,
        out_channels: int,
        num_relations: int,
        num_bases: int,
        aggr: str = "mean",
        edge_type: Optional[Tuple[Any, Any, Any]] = None,
    ):
        super().__init__()
        self.edge_type = edge_type
        self.conv = RGCNConv(
            in_channels=in_channels,
            out_channels=out_channels,
            num_relations=num_relations,
            num_bases=num_bases,
            aggr=aggr,
        )

    def _build_edge_type(
        self,
        edge_index: torch.Tensor,
        edge_type: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        """
        Build edge_type tensor if not provided.
        """
        if edge_type is not None:
            return edge_type
        
        if edge_index.numel() == 0:
            return torch.empty(0, dtype=torch.long, device=edge_index.device)
        
        if self.edge_type and len(self.edge_type) >= 2:
            rel_name = str(self.edge_type[1])
            rel_idx = abs(hash(rel_name)) % self.conv.num_relations
        else:
            rel_idx = 0
        
        edge_type = torch.full(
            (edge_index.size(1),),
            rel_idx,
            dtype=torch.long,
            device=edge_index.device,
        )
        return edge_type

    def forward(self, *args, x=None, edge_index=None, edge_type=None, **kwargs):
        """
        Forward pass supporting PyG calling patterns:
        - conv(x, edge_index)
        - conv((x_src, x_dst), edge_index)
        - conv(x, edge_index=edge_index)
        - conv(x=(x_src, x_dst), edge_index=edge_index)
        """
        # Resolve x
        if x is None:
            if len(args) > 0:
                x = args[0]
            elif "x" in kwargs:
                x = kwargs["x"]
            else:
                raise ValueError("No input features provided (x is required)")
        
        # Resolve edge_index
        if edge_index is None:
            if len(args) >= 2:
                edge_index = args[1]
            elif "edge_index" in kwargs:
                edge_index = kwargs["edge_index"]
            else:
                raise ValueError("edge_index is required")

        if not isinstance(edge_index, torch.Tensor):
            raise TypeError(f"edge_index must be a tensor, got {type(edge_index)}")
        
        # Handle tuple input (x_src, x_dst)
        if isinstance(x, tuple):
            if len(x) != 2:
                raise ValueError(
                    f"Expected tuple of length 2 for bipartite (x_src, x_dst), got {len(x)}"
                )
            x_src, x_dst = x
            
            # Choose a tensor to check dimensions
            x_for_check = None
            if isinstance(x_src, torch.Tensor):
                x_for_check = x_src
            elif isinstance(x_dst, torch.Tensor):
                x_for_check = x_dst
            else:
                raise TypeError(
                    f"At least one of x_src or x_dst must be a tensor, "
                    f"got x_src: {type(x_src)}, x_dst: {type(x_dst)}"
                )
            
            if x_for_check.dim() != 2:
                raise RuntimeError(
                    f"Input tensor must be 2D (num_nodes, num_features), "
                    f"got shape {x_for_check.shape}"
                )
            
            if self.conv.in_channels not in (-1, x_for_check.size(1)):
                raise RuntimeError(
                    f"Feature dimension mismatch in RGCNConvWrapper: "
                    f"expected {self.conv.in_channels}, got {x_for_check.size(1)}. "
                    f"Edge type: {self.edge_type}"
                )
            
            x_input = x  # pass the tuple to RGCNConv
        
        else:
            # Single tensor input
            if not isinstance(x, torch.Tensor):
                raise TypeError(f"x must be a tensor or tuple, got {type(x)}")
            
            if x.dim() != 2:
                raise RuntimeError(
                    f"x must be 2D (num_nodes, num_features), got shape {x.shape}"
                )
            
            if self.conv.in_channels not in (-1, x.size(1)):
                raise RuntimeError(
                    f"x feature dimension mismatch: expected {self.conv.in_channels}, "
                    f"got {x.size(1)}. Edge type: {self.edge_type}"
                )
            
            x_input = x
        
        edge_type = self._build_edge_type(edge_index, edge_type)
        
        return self.conv(x_input, edge_index, edge_type)


class RGCNModel(nn.Module):
    """
    Relational Graph Convolutional Network for diabetes risk classification.
    Supports heterogeneous graphs with multiple node and edge types.
    Fully GPU-accelerated.
    """
    def __init__(
        self,
        node_types: list,
        edge_types: list,
        hidden_dim: int = 128,
        num_layers: int = 2,
        num_relations: Optional[int] = None,
        num_classes: int = 2,
        dropout: float = 0.5,
        use_hetero_conv: bool = True,
        input_dims: Optional[Dict[str, int]] = None,
        device: Optional[torch.device] = None,
    ):
        super().__init__()
        
        self.node_types = node_types
        self.edge_types = edge_types
        self.hidden_dim = hidden_dim
        self.num_layers = num_layers
        self.num_classes = num_classes
        self.dropout = dropout
        self.use_hetero_conv = use_hetero_conv
        self.input_dims = input_dims or {}
        self.device = device if device is not None else get_device()
        
        if num_relations is None:
            unique_relations = set()
            for edge_type in edge_types:
                if isinstance(edge_type, tuple) and len(edge_type) >= 2:
                    unique_relations.add(edge_type[1])
            self.num_relations = len(unique_relations) if unique_relations else 1
        else:
            self.num_relations = num_relations
        
        if use_hetero_conv:
            self._build_hetero_model()
        else:
            self._build_homogeneous_model()
        
        # Move model to device
        self.to(self.device)

    def _build_hetero_model(self):
        self.convs = nn.ModuleList()
        # Linear layers for node type projections to hidden_dim
        # We project all node types to hidden_dim for consistency
        self.node_projections = nn.ModuleDict()
        # Track which node types don't receive messages (for preserving their features)
        self.non_destination_types = set()
        
        if self.input_dims:
            # Find which node types are destinations in edges
            destination_types = set()
            for edge_type in self.edge_types:
                if isinstance(edge_type, tuple) and len(edge_type) >= 3:
                    destination_types.add(edge_type[2])
            
            # Track node types that don't receive messages
            for node_type in self.input_dims.keys():
                if node_type not in destination_types:
                    self.non_destination_types.add(node_type)
            
            # Project all node types to hidden_dim before first layer
            # This ensures consistent dimensions for bipartite message passing
            for node_type, in_dim in self.input_dims.items():
                if in_dim != self.hidden_dim:
                    # Only create projection if dimension differs
                    self.node_projections[node_type] = nn.Sequential(
                        nn.Linear(in_dim, self.hidden_dim),
                        nn.ReLU(),
                        nn.Dropout(self.dropout)
                    )
            
            for i in range(self.num_layers):
                conv_dict = {}
                for edge_type in self.edge_types:
                    if isinstance(edge_type, tuple) and len(edge_type) >= 3:
                        # After first layer, all node types will be in hidden_dim space
                        # For first layer, we project inputs to hidden_dim first
                        actual_in_dim = self.hidden_dim
                        
                        conv_dict[edge_type] = RGCNConvWrapper(
                            in_channels=actual_in_dim,
                            out_channels=self.hidden_dim,
                            num_relations=self.num_relations,
                            num_bases=min(30, self.num_relations),
                            aggr="mean",
                            edge_type=edge_type,
                        )
                hetero_conv = HeteroConv(conv_dict, aggr="mean")
                self.convs.append(hetero_conv)
            
            # Verify all node types are destinations in at least one relation
            destination_types = set()
            for edge_type in self.edge_types:
                if isinstance(edge_type, tuple) and len(edge_type) >= 3:
                    destination_types.add(edge_type[2])
            
            node_types_receiving_messages = sorted(list(destination_types))
            print(f"Model initialized: {self.num_relations} relations, "
                  f"node types receiving messages: {node_types_receiving_messages}")
        
        self.patient_classifier = Linear(self.hidden_dim, self.num_classes)

    def _build_homogeneous_model(self):
        self.convs = nn.ModuleList()
        
        self.convs.append(
            RGCNConv(
                in_channels=-1,
                out_channels=self.hidden_dim,
                num_relations=self.num_relations,
                num_bases=30,
                aggr="mean",
            )
        )
        
        for _ in range(self.num_layers - 2):
            self.convs.append(
                RGCNConv(
                    in_channels=self.hidden_dim,
                    out_channels=self.hidden_dim,
                    num_relations=self.num_relations,
                    num_bases=30,
                    aggr="mean",
                )
            )
        
        if self.num_layers > 1:
            self.convs.append(
                RGCNConv(
                    in_channels=self.hidden_dim,
                    out_channels=self.hidden_dim,
                    num_relations=self.num_relations,
                    num_bases=30,
                    aggr="mean",
                )
            )
        
        self.patient_classifier = Linear(self.hidden_dim, self.num_classes)

    def forward(
        self,
        x_dict: Dict[str, torch.Tensor],
        edge_index_dict: Dict[tuple, torch.Tensor],
        edge_type_dict: Optional[Dict[tuple, torch.Tensor]] = None,
    ) -> torch.Tensor:
        if self.use_hetero_conv:
            return self._forward_hetero(x_dict, edge_index_dict)
        else:
            return self._forward_homogeneous(x_dict, edge_index_dict)

    def _forward_hetero(
        self,
        x_dict: Dict[str, torch.Tensor],
        edge_index_dict: Dict[tuple, torch.Tensor],
    ) -> torch.Tensor:
        # Ensure all tensors are on the correct device
        x_dict = {k: v.to(self.device) if not v.is_cuda and self.device.type == "cuda" else v 
                  for k, v in x_dict.items()}
        edge_index_dict = {k: v.to(self.device) if not v.is_cuda and self.device.type == "cuda" else v 
                          for k, v in edge_index_dict.items()}
        
        if len(self.convs) > 0 and self.input_dims:
            for node_type, x in x_dict.items():
                expected_dim = self.input_dims.get(node_type)
                if expected_dim is not None and x.size(1) != expected_dim:
                    raise RuntimeError(
                        f"Dimension mismatch for {node_type}: model was built with "
                        f"{expected_dim} features, but input has {x.size(1)} features."
                    )
        
        if len(self.convs) == 0:
            if self.input_dims:
                input_dims = self.input_dims.copy()
                for node_type, x in x_dict.items():
                    expected_dim = input_dims.get(node_type)
                    if expected_dim is not None and expected_dim != x.size(1):
                        print(
                            f"Warning: {node_type} dimension mismatch: "
                            f"expected {expected_dim}, got {x.size(1)}"
                        )
            else:
                input_dims = {node_type: x.size(1) for node_type, x in x_dict.items()}
            
            # Find which node types are destinations in edges
            destination_types = set()
            for edge_type in self.edge_types:
                if isinstance(edge_type, tuple) and len(edge_type) >= 3:
                    destination_types.add(edge_type[2])
            
            # Track node types that don't receive messages
            for node_type in input_dims.keys():
                if node_type not in destination_types:
                    self.non_destination_types.add(node_type)
            
            # Project all node types to hidden_dim for consistency
            # This ensures bipartite message passing works correctly
            for node_type, in_dim in input_dims.items():
                if in_dim != self.hidden_dim:
                    # Only create projection if dimension differs
                    if node_type not in self.node_projections:
                        self.node_projections[node_type] = nn.Sequential(
                            nn.Linear(in_dim, self.hidden_dim),
                            nn.ReLU(),
                            nn.Dropout(self.dropout)
                        ).to(self.device)
            
            for i in range(self.num_layers):
                conv_dict = {}
                for edge_type in self.edge_types:
                    if isinstance(edge_type, tuple) and len(edge_type) >= 3:
                        # After projection, all node types will be in hidden_dim space
                        actual_in_dim = self.hidden_dim
                        
                        conv_dict[edge_type] = RGCNConvWrapper(
                            in_channels=actual_in_dim,
                            out_channels=self.hidden_dim,
                            num_relations=self.num_relations,
                            num_bases=min(30, self.num_relations),
                            aggr="mean",
                            edge_type=edge_type,
                        )
                
                hetero_conv = HeteroConv(conv_dict, aggr="mean")
                self.convs.append(hetero_conv)
            
            # Verify all node types are destinations in at least one relation
            node_types_receiving_messages = sorted(list(destination_types))
            print(f"Model initialized: {self.num_relations} relations, "
                  f"node types receiving messages: {node_types_receiving_messages}")
        
        # Apply linear projections to all node types that need dimension reduction (before first layer)
        # This ensures all node types are in hidden_dim space for consistent message passing
        if len(self.convs) > 0:
            for node_type, proj in self.node_projections.items():
                if node_type in x_dict:
                    x_dict[node_type] = proj(x_dict[node_type])
        
        for i, conv in enumerate(self.convs):
            # Apply message passing
            x_dict_updated = conv(x_dict, edge_index_dict)
            
            # For node types that don't receive messages, keep their projected/updated features
            for node_type in self.non_destination_types:
                if node_type in x_dict and node_type not in x_dict_updated:
                    x_dict_updated[node_type] = x_dict[node_type]
            
            x_dict = x_dict_updated
            
            if i < len(self.convs) - 1:
                x_dict = {k: F.relu(v) for k, v in x_dict.items()}
                x_dict = {
                    k: F.dropout(v, p=self.dropout, training=self.training)
                    for k, v in x_dict.items()
                }
        
        patient_type = None
        for node_type in self.node_types:
            if "patient" in node_type.lower() or node_type == "Patient":
                patient_type = node_type
                break
        
        if patient_type is None and len(x_dict) > 0:
            patient_type = list(x_dict.keys())[0]
        
        if patient_type not in x_dict:
            raise ValueError(f"Patient node type '{patient_type}' not found in x_dict")
        
        patient_features = x_dict[patient_type]
        logits = self.patient_classifier(patient_features)
        return logits

    def _forward_homogeneous(
        self,
        x_dict: Dict[str, torch.Tensor],
        edge_index_dict: Dict[tuple, torch.Tensor],
    ) -> torch.Tensor:
        if len(x_dict) == 0:
            raise ValueError("x_dict is empty")
        
        node_type = list(x_dict.keys())[0]
        x = x_dict[node_type].to(self.device)
        
        edge_indices = []
        edge_types_list = []
        
        for edge_type, edge_index in edge_index_dict.items():
            edge_indices.append(edge_index.to(self.device))
            if isinstance(edge_type, tuple) and len(edge_type) >= 2:
                rel_type = edge_type[1]
                rel_idx = hash(rel_type) % self.num_relations
                edge_types_list.append(
                    torch.full(
                        (edge_index.size(1),), 
                        rel_idx, 
                        dtype=torch.long, 
                        device=self.device
                    )
                )
        
        if len(edge_indices) == 0:
            return self.patient_classifier(x)
        
        edge_index = torch.cat(edge_indices, dim=1)
        edge_type = torch.cat(edge_types_list)
        
        for i, conv in enumerate(self.convs):
            x = conv(x, edge_index, edge_type)
            if i < len(self.convs) - 1:
                x = F.relu(x)
                x = F.dropout(x, p=self.dropout, training=self.training)
        
        logits = self.patient_classifier(x)
        return logits

