"""
Configuration utilities for ML training.
"""

import yaml
from pathlib import Path
from typing import Dict, Any, Optional


def load_ml_config(config_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    Load ML configuration from YAML file.
    
    Args:
        config_path: Path to config file (default: configs/ml_config.yaml)
    
    Returns:
        Configuration dictionary (empty dict if file not found - optional for inference)
    """
    if config_path is None:
        config_path = Path(__file__).parent.parent.parent / "configs" / "ml_config.yaml"
    
    if not config_path.exists():
        # Return empty config for inference-only mode
        print(f"Config file not found: {config_path} (using defaults)")
        return {}
    
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    return config


def get_neo4j_config(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Get Neo4j configuration.
    
    Args:
        config: Optional config dict (if None, loads from file)
    
    Returns:
        Neo4j configuration dictionary
    """
    if config is None:
        config = load_ml_config()
    
    neo4j_config = config.get("neo4j", {})
    
    # Fallback to environment variables
    import os
    return {
        "uri": neo4j_config.get("uri", os.getenv("NEO4J_URI", "bolt://localhost:7687")),
        "user": neo4j_config.get("user", os.getenv("NEO4J_USER", "neo4j")),
        "password": neo4j_config.get("password", os.getenv("NEO4J_PASSWORD", "password")),
        "database": neo4j_config.get("database", os.getenv("NEO4J_DATABASE", "healthsage"))
    }


def get_training_config(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Get training configuration.
    
    Args:
        config: Optional config dict (if None, loads from file)
    
    Returns:
        Training configuration dictionary
    """
    if config is None:
        config = load_ml_config()
    
    training_config = config.get("training", {})
    
    return {
        "batch_size": training_config.get("batch_size", 64),
        "learning_rate": training_config.get("learning_rate", 0.001),
        "num_epochs": training_config.get("num_epochs", 100),
        "device": training_config.get("device", "cpu"),
        "early_stopping_patience": training_config.get("early_stopping_patience", 10),
        "early_stopping_min_delta": training_config.get("early_stopping_min_delta", 0.001)
    }

