"""
Comprehensive metrics for model evaluation.
Includes accuracy, precision, recall, F1, ROC-AUC, PR-AUC, confusion matrix, calibration, and Brier score.
"""

import numpy as np
import torch
from typing import Dict, Tuple, Optional, List
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, average_precision_score, confusion_matrix,
    brier_score_loss
)
from sklearn.calibration import calibration_curve
import matplotlib.pyplot as plt


def compute_classification_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_proba: Optional[np.ndarray] = None,
    average: str = 'macro'
) -> Dict[str, float]:
    """
    Compute comprehensive classification metrics.
    
    Args:
        y_true: True labels
        y_pred: Predicted labels
        y_proba: Predicted probabilities (for ROC-AUC, PR-AUC, calibration)
        average: Averaging strategy for multi-class ('macro', 'micro', 'weighted')
    
    Returns:
        Dictionary of metric names to values
    """
    metrics = {}
    
    # Basic metrics
    metrics['accuracy'] = accuracy_score(y_true, y_pred)
    metrics['precision'] = precision_score(y_true, y_pred, average=average, zero_division=0)
    metrics['recall'] = recall_score(y_true, y_pred, average=average, zero_division=0)
    metrics['f1'] = f1_score(y_true, y_pred, average=average, zero_division=0)
    
    # Probability-based metrics (if available)
    if y_proba is not None:
        n_classes = len(np.unique(y_true))
        
        # ROC-AUC
        if n_classes == 2:
            # Binary classification
            try:
                metrics['roc_auc'] = roc_auc_score(y_true, y_proba[:, 1] if y_proba.ndim > 1 else y_proba)
            except ValueError:
                metrics['roc_auc'] = 0.0
        else:
            # Multi-class: use one-vs-rest
            try:
                metrics['roc_auc'] = roc_auc_score(
                    y_true, y_proba, multi_class='ovr', average=average
                )
            except ValueError:
                metrics['roc_auc'] = 0.0
        
        # PR-AUC (Average Precision)
        if n_classes == 2:
            try:
                metrics['pr_auc'] = average_precision_score(y_true, y_proba[:, 1] if y_proba.ndim > 1 else y_proba)
            except ValueError:
                metrics['pr_auc'] = 0.0
        else:
            # Multi-class: use one-vs-rest
            try:
                metrics['pr_auc'] = average_precision_score(y_true, y_proba, average=average)
            except ValueError:
                metrics['pr_auc'] = 0.0
        
        # Brier score
        if n_classes == 2:
            try:
                metrics['brier_score'] = brier_score_loss(
                    y_true, y_proba[:, 1] if y_proba.ndim > 1 else y_proba
                )
            except ValueError:
                metrics['brier_score'] = 1.0
        else:
            # Multi-class Brier score
            try:
                y_true_onehot = np.eye(n_classes)[y_true]
                metrics['brier_score'] = np.mean(np.sum((y_proba - y_true_onehot) ** 2, axis=1))
            except (ValueError, IndexError):
                metrics['brier_score'] = 1.0
    
    return metrics


def compute_confusion_matrix(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    labels: Optional[np.ndarray] = None
) -> np.ndarray:
    """
    Compute confusion matrix.
    
    Args:
        y_true: True labels
        y_pred: Predicted labels
        labels: Optional label order
    
    Returns:
        Confusion matrix
    """
    return confusion_matrix(y_true, y_pred, labels=labels)


def compute_calibration_curve(
    y_true: np.ndarray,
    y_proba: np.ndarray,
    n_bins: int = 10
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Compute calibration curve.
    
    Args:
        y_true: True binary labels
        y_proba: Predicted probabilities
        n_bins: Number of bins
    
    Returns:
        Tuple of (fraction_of_positives, mean_predicted_value)
    """
    if y_proba.ndim > 1:
        y_proba = y_proba[:, 1]  # Use positive class probabilities
    
    return calibration_curve(y_true, y_proba, n_bins=n_bins)


def plot_calibration_curve(
    y_true: np.ndarray,
    y_proba: np.ndarray,
    save_path: Optional[str] = None,
    n_bins: int = 10
):
    """
    Plot calibration curve.
    
    Args:
        y_true: True binary labels
        y_proba: Predicted probabilities
        save_path: Optional path to save plot
        n_bins: Number of bins
    """
    fraction_of_positives, mean_predicted_value = compute_calibration_curve(
        y_true, y_proba, n_bins
    )
    
    plt.figure(figsize=(8, 6))
    plt.plot(mean_predicted_value, fraction_of_positives, "s-", label="Model")
    plt.plot([0, 1], [0, 1], "k--", label="Perfectly calibrated")
    plt.xlabel("Mean Predicted Probability")
    plt.ylabel("Fraction of Positives")
    plt.title("Calibration Curve")
    plt.legend()
    plt.grid(True, alpha=0.3)
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"✓ Saved calibration curve to {save_path}")
    
    plt.close()


def plot_confusion_matrix(
    cm: np.ndarray,
    labels: Optional[List[str]] = None,
    save_path: Optional[str] = None
):
    """
    Plot confusion matrix.
    
    Args:
        cm: Confusion matrix
        labels: Optional label names
        save_path: Optional path to save plot
    """
    plt.figure(figsize=(8, 6))
    plt.imshow(cm, interpolation='nearest', cmap=plt.cm.Blues)
    plt.colorbar()
    
    if labels is None:
        labels = [str(i) for i in range(len(cm))]
    
    tick_marks = np.arange(len(labels))
    plt.xticks(tick_marks, labels, rotation=45)
    plt.yticks(tick_marks, labels)
    
    # Add text annotations
    thresh = cm.max() / 2.
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            plt.text(j, i, format(cm[i, j], 'd'),
                    horizontalalignment="center",
                    color="white" if cm[i, j] > thresh else "black")
    
    plt.ylabel('True Label')
    plt.xlabel('Predicted Label')
    plt.title('Confusion Matrix')
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"✓ Saved confusion matrix to {save_path}")
    
    plt.close()

