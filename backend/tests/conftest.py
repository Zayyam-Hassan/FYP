"""
Pytest configuration and fixtures for HealthSage test suite
"""
import pytest
import sys
from pathlib import Path
from typing import Dict, Any

# Add backend to path
backend_dir = Path(__file__).parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

# Test configuration
TEST_ARTIFACTS_DIR = backend_dir / "ml_service" / "artifacts"
TEST_MODEL_PATH = TEST_ARTIFACTS_DIR / "models" / "inductive_sage" / "inductive_sage_model.pt"


@pytest.fixture
def artifacts_dir():
    """Fixture for artifacts directory."""
    return TEST_ARTIFACTS_DIR


@pytest.fixture
def model_path():
    """Fixture for model checkpoint path."""
    return TEST_MODEL_PATH


@pytest.fixture
def sample_patient_data():
    """Fixture for sample patient data."""
    return {
        "patient_id": "TEST001",
        "demographics": {
            "age": 45,
            "gender": "Male"
        },
        "lab_tests": {
            "hba1c": 6.5,
            "glucose": 120,
            "cholesterol": 200,
            "hdl": 50,
            "ldl": 130,
            "triglycerides": 150,
            "urea": 5.0,
            "creatinine": 1.0
        },
        "vital_signs": {
            "bmi": 25.3,
            "systolic_bp": 120,
            "diastolic_bp": 80
        },
        "conditions": ["Hypertension", "Type2Diabetes"],
        "medications": [101, 102]
    }


@pytest.fixture
def sample_patients_batch():
    """Fixture for batch of sample patients (5000+ for integration tests)."""
    patients = []
    for i in range(5000):
        patients.append({
            "patient_id": f"PAT{i:04d}",
            "demographics": {
                "age": 30 + (i % 50),
                "gender": "Male" if i % 2 == 0 else "Female"
            },
            "lab_tests": {
                "hba1c": 5.0 + (i % 3) * 0.5,
                "glucose": 90 + (i % 40),
                "cholesterol": 150 + (i % 100),
                "hdl": 40 + (i % 30),
                "ldl": 100 + (i % 70),
                "triglycerides": 100 + (i % 100),
                "urea": 4.0 + (i % 3),
                "creatinine": 0.8 + (i % 0.4)
            },
            "vital_signs": {
                "bmi": 20 + (i % 15),
                "systolic_bp": 110 + (i % 30),
                "diastolic_bp": 70 + (i % 20)
            },
            "conditions": ["Hypertension"] if i % 3 == 0 else [],
            "medications": [101] if i % 4 == 0 else []
        })
    return patients


@pytest.fixture
def node_types():
    """Fixture for node types used in GraphSAGE model."""
    return [
        "Resource",
        "Demographics",
        "DiabetesPatientRecord",
        "LabTest",
        "VitalSign",
        "Medication"
    ]


@pytest.fixture
def edge_types():
    """Fixture for edge types used in GraphSAGE model."""
    return [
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


@pytest.fixture
def input_dims(node_types):
    """Fixture for input dimensions for each node type."""
    return {
        "DiabetesPatientRecord": 212,  # 12 numeric + 200 embedding
        "Demographics": 200,  # DistMult embedding
        "LabTest": 200,  # DistMult embedding
        "VitalSign": 200,  # DistMult embedding
        "Medication": 768,  # BioBERT embedding
        "Resource": 200,  # DistMult embedding
    }

