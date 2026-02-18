"""
Data splitting utilities for train/val/test splits.
"""

import numpy as np
from typing import List, Tuple, Optional, Any
from sklearn.model_selection import train_test_split


def stratified_split(
    indices: List[int],
    labels: List[Any],
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    random_state: int = 42
) -> Tuple[List[int], List[int], List[int]]:
    """
    Create stratified train/val/test splits.
    
    Args:
        indices: List of sample indices
        labels: List of labels (for stratification), must be aligned with indices
        train_ratio: Training set ratio (default: 0.7)
        val_ratio: Validation set ratio (default: 0.15)
        test_ratio: Test set ratio (default: 0.15)
        random_state: Random seed
    
    Returns:
        Tuple of (train_indices, val_indices, test_indices)
    """
    assert abs(train_ratio + val_ratio + test_ratio - 1.0) < 1e-6, "Ratios must sum to 1.0"
    assert len(indices) == len(labels), f"indices and labels must have same length: {len(indices)} vs {len(labels)}"
    
    # Create mapping from index to label for easy lookup
    index_to_label = {idx: label for idx, label in zip(indices, labels)}
    
    # First split: train vs (val + test)
    train_indices, temp_indices = train_test_split(
        indices,
        test_size=(1 - train_ratio),
        stratify=labels,
        random_state=random_state
    )
    
    # Second split: val vs test
    val_size = val_ratio / (val_ratio + test_ratio)
    temp_labels = [index_to_label[i] for i in temp_indices]
    val_indices, test_indices = train_test_split(
        temp_indices,
        test_size=(1 - val_size),
        stratify=temp_labels if labels else None,
        random_state=random_state
    )
    
    return train_indices, val_indices, test_indices


def simple_split(
    indices: List[int],
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    random_state: int = 42
) -> Tuple[List[int], List[int], List[int]]:
    """
    Create simple random train/val/test splits (no stratification).
    
    Args:
        indices: List of sample indices
        train_ratio: Training set ratio (default: 0.7)
        val_ratio: Validation set ratio (default: 0.15)
        test_ratio: Test set ratio (default: 0.15)
        random_state: Random seed
    
    Returns:
        Tuple of (train_indices, val_indices, test_indices)
    """
    assert abs(train_ratio + val_ratio + test_ratio - 1.0) < 1e-6, "Ratios must sum to 1.0"
    
    np.random.seed(random_state)
    indices_shuffled = np.random.permutation(indices)
    
    n = len(indices)
    n_train = int(n * train_ratio)
    n_val = int(n * val_ratio)
    
    train_indices = indices_shuffled[:n_train].tolist()
    val_indices = indices_shuffled[n_train:n_train + n_val].tolist()
    test_indices = indices_shuffled[n_train + n_val:].tolist()
    
    return train_indices, val_indices, test_indices

