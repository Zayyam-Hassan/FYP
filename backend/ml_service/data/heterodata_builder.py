"""
Build HeteroData from pre-computed TSV files (no Neo4j queries).

Uses:
- kg_triples.tsv: Graph structure (edges)
- entity_map.tsv: Node types and properties (including labels)
- relation_map.tsv: Relation type mappings
- Pre-computed embeddings from Day 1
- Pre-computed features from Day 1
"""

import sys
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
import torch
from torch_geometric.data import HeteroData
import pandas as pd
import json
import ast

# Use relative imports
from ..data.preprocess import extract_numeric_features, normalize_features


def load_embeddings(embeddings_dir: Path) -> Tuple[np.ndarray, Dict[str, int], Dict[str, int]]:
    """
    Load DistMult entity embeddings and ID mappings.
    
    Args:
        embeddings_dir: Directory containing embeddings
    
    Returns:
        Tuple of (entity_embeddings, entity_uri_to_idx, relation_type_to_idx)
    """
    entity_emb_file = embeddings_dir / "entity_embeddings.npy"
    entity_id_mapping_file = embeddings_dir / "entity_id_mapping.json"
    relation_id_mapping_file = embeddings_dir / "relation_id_mapping.json"
    
    if not entity_emb_file.exists():
        raise FileNotFoundError(f"Entity embeddings not found: {entity_emb_file}")
    
    # Load embeddings using memory mapping for large files
    try:
        entity_embeddings = np.load(entity_emb_file, mmap_mode='r')
        print(f"  Loaded embeddings with memory mapping (shape: {entity_embeddings.shape})")
    except Exception as e:
        print(f"  Memory mapping failed, using regular load: {e}")
        entity_embeddings = np.load(entity_emb_file)
    
    # Load entity ID mapping (maps embedding index to entity URI/ID)
    entity_uri_to_idx = {}
    if entity_id_mapping_file.exists():
        with open(entity_id_mapping_file, 'r') as f:
            entity_id_map = json.load(f)
            # Map is: {embedding_index: entity_id}
            # We need reverse: {entity_id: embedding_index}
            for emb_idx_str, entity_id in entity_id_map.items():
                try:
                    emb_idx = int(emb_idx_str)
                    entity_uri_to_idx[str(entity_id)] = emb_idx
                except (ValueError, TypeError):
                    continue
        print(f"  Loaded {len(entity_uri_to_idx)} entity ID mappings")
    
    # Load relation ID mapping
    relation_type_to_idx = {}
    if relation_id_mapping_file.exists():
        with open(relation_id_mapping_file, 'r') as f:
            relation_id_map = json.load(f)
            relation_type_to_idx = {k: v for k, v in relation_id_map.items()}
        print(f"  Loaded {len(relation_type_to_idx)} relation mappings")
    
    return entity_embeddings, entity_uri_to_idx, relation_type_to_idx


def load_biobert_embeddings(embeddings_dir: Path) -> Tuple[np.ndarray, np.ndarray]:
    """
    Load BioBERT medication embeddings.
    
    Args:
        embeddings_dir: Directory containing BioBERT embeddings
    
    Returns:
        Tuple of (medication_embeddings, medication_ids)
    """
    emb_file = embeddings_dir / "medication_embeddings.npy"
    ids_file = embeddings_dir / "medication_embeddings_ids.npy"
    
    if not emb_file.exists():
        return None, None
    
    embeddings = np.load(emb_file)
    medication_ids = np.load(ids_file) if ids_file.exists() else np.arange(len(embeddings))
    
    return embeddings, medication_ids


def parse_properties(prop_str: str) -> Dict[str, Any]:
    """Parse properties string from entity_map.tsv."""
    try:
        # Properties are stored as string representation of dict
        props = ast.literal_eval(prop_str)
        return props if isinstance(props, dict) else {}
    except:
        return {}


def build_heterodata_from_tsv(
    base_dir: Path,
    kg_triples_file: Optional[Path] = None,
    entity_map_file: Optional[Path] = None,
    relation_map_file: Optional[Path] = None,
    embeddings_dir: Optional[Path] = None,
    biobert_dir: Optional[Path] = None,
    features_csv: Optional[Path] = None,
) -> Tuple[HeteroData, int]:
    """
    Build HeteroData directly from TSV files (no Neo4j queries).
    
    Args:
        base_dir: Base directory for data files
        kg_triples_file: Path to kg_triples.tsv (default: data/ml/kg_export/kg_triples.tsv)
        entity_map_file: Path to entity_map.tsv (default: data/ml/kg_export/entity_map.tsv)
        relation_map_file: Path to relation_map.tsv (default: data/ml/kg_export/relation_map.tsv)
        embeddings_dir: Directory containing DistMult embeddings
        biobert_dir: Directory containing BioBERT embeddings
        features_csv: Path to preprocessed features CSV
    
    Returns:
        Tuple of (HeteroData object, reverse_edges_count)
    """
    print("Building HeteroData from TSV files (no Neo4j queries)...")
    
    # Set default paths - use artifacts directory
    artifacts_dir = Path(__file__).parent.parent / "artifacts"
    if kg_triples_file is None:
        kg_triples_file = artifacts_dir / "kg_export" / "kg_triples.tsv"
    if entity_map_file is None:
        entity_map_file = artifacts_dir / "kg_export" / "entity_map.tsv"
    if relation_map_file is None:
        relation_map_file = artifacts_dir / "kg_export" / "relation_map.tsv"
    if embeddings_dir is None:
        embeddings_dir = artifacts_dir / "embeddings" / "distmult"
    if biobert_dir is None:
        biobert_dir = artifacts_dir / "embeddings" / "biobert"
    if features_csv is None:
        features_csv = artifacts_dir / "processed" / "clinical_features_normalized.csv"
    
    # Check required files
    if not kg_triples_file.exists():
        raise FileNotFoundError(f"KG triples file not found: {kg_triples_file}")
    if not entity_map_file.exists():
        raise FileNotFoundError(f"Entity map file not found: {entity_map_file}")
    
    # Load pre-computed embeddings
    entity_embeddings = None
    entity_uri_to_idx = {}
    if embeddings_dir.exists():
        print("Loading DistMult embeddings...")
        entity_embeddings, entity_uri_to_idx, _ = load_embeddings(embeddings_dir)
    
    biobert_embeddings = None
    biobert_id_to_idx = {}
    if biobert_dir.exists():
        print("Loading BioBERT embeddings...")
        biobert_emb, biobert_ids = load_biobert_embeddings(biobert_dir)
        if biobert_emb is not None:
            biobert_embeddings = biobert_emb
            biobert_id_to_idx = {int(mid): idx for idx, mid in enumerate(biobert_ids)}
            print(f"  Loaded {len(biobert_embeddings)} medication embeddings")
    
    # Load entity map (node_id -> labels, properties)
    print("Loading entity map...")
    entity_df = pd.read_csv(entity_map_file, sep='\t', low_memory=False)
    print(f"  Loaded {len(entity_df)} entities")
    
    # Filter to only labeled patients
    print("Filtering labeled patients...")
    patient_nodes = []
    patient_node_ids = []  # Neo4j internal IDs
    patient_labels_list = []
    patient_uris = []  # URIs for mapping to embeddings
    
    for _, row in entity_df.iterrows():
        labels_str = row.get('labels', '')
        props_str = row.get('properties', '{}')
        
        # Check if it's a patient node
        if 'Patient' in labels_str or 'DiabetesPatientRecord' in labels_str:
            props = parse_properties(props_str)
            
            # Check if it has a diabetes label
            diabetes_label = props.get('ns0__hasDiabetesClass')
            if diabetes_label is not None:
                node_id = int(row['node_id'])
                patient_nodes.append({
                    'node_id': node_id,
                    'labels': labels_str,
                    'properties': props
                })
                patient_node_ids.append(node_id)
                
                # Get patient ID and URI
                patient_id = props.get('ns0__patientID') or props.get('ns0__hasPatientNumber')
                uri = props.get('uri', '')
                patient_uris.append(uri)
                
                # Convert label to int (Y/P = 1, N/other = 0)
                if diabetes_label in ['Y', 'P', '1', 1]:
                    patient_labels_list.append(1)
                else:
                    patient_labels_list.append(0)
    
    print(f"  Found {len(patient_nodes)} labeled patients")
    if len(patient_nodes) == 0:
        raise ValueError("No labeled patients found in entity_map.tsv")
    
    # Load preprocessed features
    features_df = None
    if features_csv.exists():
        print("Loading preprocessed features...")
        features_df = pd.read_csv(features_csv)
        # Filter to labeled patients only
        if "diabetes_label" in features_df.columns:
            features_df = features_df[features_df["diabetes_label"].notna()].copy()
        print(f"  Loaded {len(features_df)} patient records with features")
    
    # Load KG triples (graph structure)
    print("Loading graph structure from kg_triples.tsv...")
    print("  This may take a moment for large files...")
    triples_df = pd.read_csv(kg_triples_file, sep='\t', low_memory=False)
    print(f"  Loaded {len(triples_df)} triples")
    
    # Build node type mappings
    print("Building node type mappings...")
    node_id_to_type = {}  # Neo4j node_id -> node_type
    node_id_to_uri = {}  # Neo4j node_id -> URI
    node_type_to_nodes = {}  # node_type -> {node_id: node_idx}
    
    # Process all entities to determine node types
    for _, row in entity_df.iterrows():
        node_id = int(row['node_id'])
        labels_str = row.get('labels', '')
        props_str = row.get('properties', '{}')
        props = parse_properties(props_str)
        
        # Determine node type from labels
        node_type = "Resource"  # Default
        if 'Patient' in labels_str or 'DiabetesPatientRecord' in labels_str:
            node_type = "DiabetesPatientRecord"
        elif 'LabTest' in labels_str:
            node_type = "LabTest"
        elif 'VitalSign' in labels_str:
            node_type = "VitalSign"
        elif 'Medication' in labels_str:
            node_type = "Medication"
        elif 'Demographics' in labels_str:
            node_type = "Demographics"
        
        node_id_to_type[node_id] = node_type
        node_id_to_uri[node_id] = props.get('uri', '')
        
        # Initialize node type dict if needed
        if node_type not in node_type_to_nodes:
            node_type_to_nodes[node_type] = {}
    
    # Assign indices to nodes within each type
    for node_type in node_type_to_nodes:
        node_ids = [nid for nid, ntype in node_id_to_type.items() if ntype == node_type]
        for idx, node_id in enumerate(node_ids):
            node_type_to_nodes[node_type][node_id] = idx
    
    print(f"  Node types: {list(node_type_to_nodes.keys())}")
    for node_type, nodes_dict in node_type_to_nodes.items():
        print(f"    {node_type}: {len(nodes_dict)} nodes")
    
    # Build edge_index_dict from triples
    print("Building edge index...")
    edge_dict = {}  # (src_type, rel_type, dst_type) -> [[src_indices], [dst_indices]]
    
    for _, row in triples_df.iterrows():
        head_id = int(row['head_id'])
        tail_id = int(row['tail_id'])
        rel_type = row['relation_type']
        
        # Get node types
        src_type = node_id_to_type.get(head_id)
        dst_type = node_id_to_type.get(tail_id)
        
        if src_type is None or dst_type is None:
            continue
        
        # Clean relation type
        rel_type_clean = rel_type.replace("ns0__", "").replace("__", "_")
        
        # Get node indices within their types
        if head_id not in node_type_to_nodes[src_type] or tail_id not in node_type_to_nodes[dst_type]:
            continue
        
        src_idx = node_type_to_nodes[src_type][head_id]
        dst_idx = node_type_to_nodes[dst_type][tail_id]
        
        edge_key = (src_type, rel_type_clean, dst_type)
        if edge_key not in edge_dict:
            edge_dict[edge_key] = [[], []]
        
        edge_dict[edge_key][0].append(src_idx)
        edge_dict[edge_key][1].append(dst_idx)
    
    print(f"  Built {len(edge_dict)} edge types")
    
    # Build HeteroData
    print("Building HeteroData structure...")
    data = HeteroData()
    
    # Add nodes and features for each node type
    for node_type, nodes_dict in node_type_to_nodes.items():
        num_nodes = len(nodes_dict)
        print(f"  Processing {node_type}: {num_nodes} nodes")
        
        feature_dim = 0
        features = None
        
        # For patient nodes, use pre-computed features
        if node_type == "DiabetesPatientRecord":
            if features_df is not None and len(features_df) > 0:
                # Extract numeric features
                feature_cols = [col for col in features_df.columns 
                              if col not in ["patient_id", "patient_node_id", "diabetes_label"]]
                
                node_features_list = []
                reverse_node_id_map = {v: k for k, v in nodes_dict.items()}  # node_idx -> node_id
                
                for node_idx in range(num_nodes):
                    node_id = reverse_node_id_map[node_idx]
                    # Try to find matching patient in features_df
                    # Match by node_id or patient_id
                    matching = None
                    if "patient_node_id" in features_df.columns:
                        matching = features_df[features_df["patient_node_id"] == node_id]
                    if len(matching) == 0 and "patient_id" in features_df.columns:
                        # Try matching by patient ID from properties
                        node_uri = node_id_to_uri.get(node_id, '')
                        # Extract patient ID from URI or properties
                        for pid in features_df["patient_id"]:
                            if str(pid) in node_uri or str(node_id) == str(pid):
                                matching = features_df[features_df["patient_id"] == pid]
                                break
                    
                    if len(matching) > 0:
                        feat_row = matching[feature_cols].values[0]
                        feat_row = np.nan_to_num(feat_row, nan=0.0)
                    else:
                        feat_row = np.zeros(len(feature_cols))
                    
                    node_features_list.append(feat_row)
                
                features = np.array(node_features_list, dtype=np.float32)
                feature_dim = features.shape[1] if len(features) > 0 else 0
            else:
                # No features CSV, create zero features
                features = np.zeros((num_nodes, 200), dtype=np.float32)
                feature_dim = 200
        
        # Add DistMult embeddings for all nodes
        if entity_embeddings is not None:
            emb_dim = entity_embeddings.shape[1]
            node_embs = np.zeros((num_nodes, emb_dim), dtype=np.float32)
            
            for node_id, node_idx in nodes_dict.items():
                node_uri = node_id_to_uri.get(node_id, '')
                # Try to find embedding by URI
                if node_uri in entity_uri_to_idx:
                    emb_idx = entity_uri_to_idx[node_uri]
                    if emb_idx < len(entity_embeddings):
                        if isinstance(entity_embeddings, np.memmap):
                            node_embs[node_idx] = np.array(entity_embeddings[emb_idx], dtype=np.float32)
                        else:
                            node_embs[node_idx] = entity_embeddings[emb_idx].astype(np.float32)
            
            if feature_dim > 0:
                features = np.concatenate([features, node_embs], axis=1)
            else:
                features = node_embs
            feature_dim = features.shape[1]
        
        # Add BioBERT embeddings for Medication nodes
        if node_type == "Medication" and biobert_embeddings is not None:
            biobert_dim = biobert_embeddings.shape[1]
            med_embs = np.zeros((num_nodes, biobert_dim), dtype=np.float32)
            
            for node_id, node_idx in nodes_dict.items():
                node_uri = node_id_to_uri.get(node_id, '')
                # Try to match medication ID
                # This would need medication_id_to_idx mapping
                # For now, skip if not available
                pass
            
            if feature_dim > 0:
                features = np.concatenate([features, med_embs], axis=1)
            else:
                features = med_embs
            feature_dim = features.shape[1]
        
        # Default: create minimal features
        if feature_dim == 0:
            features = np.ones((num_nodes, 1), dtype=np.float32)
            feature_dim = 1
        
        # Ensure features are valid
        features = np.nan_to_num(features, nan=0.0, posinf=0.0, neginf=0.0)
        features = features.astype(np.float32)
        
        # Store in HeteroData
        data[node_type].num_nodes = num_nodes
        data[node_type].x = torch.tensor(features, dtype=torch.float32)
        
        # Add labels for patient nodes (only for labeled patients)
        if node_type == "DiabetesPatientRecord":
            # Initialize with -1 (invalid/unlabeled)
            labels = np.full(num_nodes, -1, dtype=int)
            reverse_node_id_map = {v: k for k, v in nodes_dict.items()}
            
            labeled_count = 0
            for node_idx in range(num_nodes):
                node_id = reverse_node_id_map[node_idx]
                if node_id in patient_node_ids:
                    label_idx = patient_node_ids.index(node_id)
                    if label_idx < len(patient_labels_list):
                        labels[node_idx] = patient_labels_list[label_idx]
                        labeled_count += 1
            
            data[node_type].y = torch.tensor(labels, dtype=torch.long)
            # Only count valid labels (>= 0)
            valid_labels = labels[labels >= 0]
            if len(valid_labels) > 0:
                unique_labels = np.unique(valid_labels)
                print(f"    Labels: {labeled_count} labeled out of {num_nodes} total, unique: {unique_labels}, distribution: {np.bincount(valid_labels)}")
            else:
                print(f"    Labels: {labeled_count} labeled out of {num_nodes} total (no valid labels found)")
    
    # Add edges to HeteroData
    print("Adding edges...")
    reverse_edges_count = 0
    
    for (src_type, rel_type, dst_type), edge_list in edge_dict.items():
        if len(edge_list[0]) == 0:
            continue
        
        edge_index = torch.tensor(edge_list, dtype=torch.long)
        data[src_type, rel_type, dst_type].edge_index = edge_index
        
        # Create reverse edge
        rev_rel_type = f"REV_{rel_type}"
        reverse_edge_index = edge_index.flip(0)
        data[dst_type, rev_rel_type, src_type].edge_index = reverse_edge_index
        reverse_edges_count += 1
    
    # Summary
    print(f"\n✓ Built HeteroData with {len(data.node_types)} node types and {len(data.edge_types)} edge types")
    print(f"\nNode Summary:")
    for node_type in data.node_types:
        num_nodes = data[node_type].num_nodes
        feat_shape = data[node_type].x.shape if hasattr(data[node_type], 'x') else (0, 0)
        has_labels = hasattr(data[node_type], 'y') and data[node_type].y is not None
        print(f"  {node_type}: {num_nodes} nodes, features: {feat_shape}, labels: {has_labels}")
    
    print(f"\nEdge Summary:")
    total_edges = 0
    for edge_type in data.edge_types:
        num_edges = data[edge_type].edge_index.shape[1]
        total_edges += num_edges
        print(f"  {edge_type}: {num_edges} edges")
    print(f"  Total edges: {total_edges}")
    print(f"  Reverse edges added: {reverse_edges_count}")
    
    return data, reverse_edges_count


def build_heterodata_from_neo4j(
    client=None,  # Not used when using TSV
    patient_ids: Optional[List[str]] = None,
    depth: int = 2,
    embeddings_dir: Optional[Path] = None,
    biobert_dir: Optional[Path] = None,
    feature_scaler_path: Optional[Path] = None,
    use_precomputed: bool = True,
) -> Tuple[HeteroData, int]:
    """
    Build HeteroData from TSV files (no Neo4j queries).
    
    This function maintains the same interface as before but uses TSV files instead.
    """
    # Use artifacts directory
    artifacts_dir = Path(__file__).parent.parent / "artifacts"
    
    # Always use TSV files now
    print("Building HeteroData from TSV files (no Neo4j required)...")
    return build_heterodata_from_tsv(
        base_dir=artifacts_dir.parent,  # Pass parent for compatibility, but paths are overridden
        embeddings_dir=embeddings_dir or artifacts_dir / "embeddings" / "distmult",
        biobert_dir=biobert_dir or artifacts_dir / "embeddings" / "biobert",
    )
