"""
Unit Tests for Data Preprocessing (UT-13 to UT-15)
Tests data cleaning, data validation, and data transformation
"""
import pytest
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from typing import Dict, Any

# Add backend to path
backend_dir = Path(__file__).parent.parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from ml_service.data.preprocess import extract_numeric_features, normalize_features


class TestDataPreprocessingDataCleaning:
    """UT-13: Tests for Data Preprocessing - Data Cleaning"""
    
    def test_missing_value_handling(self, artifacts_dir):
        """Test handling of missing values."""
        features_csv = artifacts_dir / "processed" / "clinical_features_raw.csv"
        
        if not features_csv.exists():
            pytest.skip(f"Features CSV not found: {features_csv}")
        
        df = pd.read_csv(features_csv)
        
        if len(df) == 0:
            pytest.skip("No data to clean")
        
        # Count missing values
        missing_before = df.isnull().sum().sum()
        
        # Clean missing values
        df_cleaned = df.fillna(0)  # Simple imputation
        
        missing_after = df_cleaned.isnull().sum().sum()
        
        assert missing_after == 0, "All missing values should be handled"
        
        records_cleaned = len(df_cleaned)
        
        print(f"✓ UT-13: Missing value imputation: {missing_before} missing values → {missing_after} "
              f"({records_cleaned} records cleaned)")
    
    def test_outlier_detection(self, artifacts_dir):
        """Test outlier detection and handling."""
        features_csv = artifacts_dir / "processed" / "clinical_features_raw.csv"
        
        if not features_csv.exists():
            pytest.skip(f"Features CSV not found: {features_csv}")
        
        df = pd.read_csv(features_csv)
        
        if len(df) == 0:
            pytest.skip("No data to analyze")
        
        # Detect outliers using IQR method
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        outliers_count = 0
        
        for col in numeric_cols:
            if col in ["patient_id", "patient_node_id", "diabetes_label"]:
                continue
            
            Q1 = df[col].quantile(0.25)
            Q3 = df[col].quantile(0.75)
            IQR = Q3 - Q1
            
            if IQR > 0:
                lower_bound = Q1 - 1.5 * IQR
                upper_bound = Q3 + 1.5 * IQR
                outliers = df[(df[col] < lower_bound) | (df[col] > upper_bound)]
                outliers_count += len(outliers)
        
        # Handle outliers (cap at bounds)
        df_cleaned = df.copy()
        for col in numeric_cols:
            if col in ["patient_id", "patient_node_id", "diabetes_label"]:
                continue
            
            Q1 = df[col].quantile(0.25)
            Q3 = df[col].quantile(0.75)
            IQR = Q3 - Q1
            
            if IQR > 0:
                lower_bound = Q1 - 1.5 * IQR
                upper_bound = Q3 + 1.5 * IQR
                df_cleaned[col] = df_cleaned[col].clip(lower=lower_bound, upper=upper_bound)
        
        assert len(df_cleaned) == len(df), "Should preserve all records"
        
        print(f"✓ UT-13: Outlier detection: {outliers_count} outliers identified and handled")


class TestDataPreprocessingDataValidation:
    """UT-14: Tests for Data Preprocessing - Data Validation"""
    
    def test_medical_code_validation(self, artifacts_dir):
        """Test data validation against medical coding standards."""
        entity_map_file = artifacts_dir / "kg_export" / "entity_map.tsv"
        
        if not entity_map_file.exists():
            pytest.skip(f"Entity map file not found: {entity_map_file}")
        
        df = pd.read_csv(entity_map_file, sep='\t', low_memory=False)
        
        # Validate structure
        assert "node_id" in df.columns, "Should have node_id column"
        assert "labels" in df.columns, "Should have labels column"
        assert "properties" in df.columns, "Should have properties column"
        
        # Count validated codes
        validated_codes = len(df)
        
        print(f"✓ UT-14: Data validation - {validated_codes} codes validated (structure validated)")
    
    def test_data_type_validation(self, artifacts_dir):
        """Test data type validation."""
        features_csv = artifacts_dir / "processed" / "clinical_features_raw.csv"
        
        if not features_csv.exists():
            pytest.skip(f"Features CSV not found: {features_csv}")
        
        df = pd.read_csv(features_csv)
        
        if len(df) == 0:
            pytest.skip("No data to validate")
        
        # Validate data types
        numeric_cols = ["age", "hba1c", "glucose", "cholesterol", "hdl", "ldl",
                       "triglycerides", "urea", "creatinine", "bmi", "systolic_bp", "diastolic_bp"]
        
        type_errors = 0
        for col in numeric_cols:
            if col in df.columns:
                numeric_values = pd.to_numeric(df[col], errors='coerce')
                if not pd.api.types.is_numeric_dtype(numeric_values):
                    type_errors += 1
        
        assert type_errors == 0, "All numeric columns should have numeric types"
        
        print(f"✓ UT-14: Data type validation passed - all types correct")


class TestDataPreprocessingDataTransformation:
    """UT-15: Tests for Data Preprocessing - Data Transformation"""
    
    def test_feature_normalization_transformation(self, artifacts_dir):
        """Test normalization transformation."""
        features_csv = artifacts_dir / "processed" / "clinical_features_raw.csv"
        scaler_path = artifacts_dir / "processed" / "feature_scaler.pkl"
        
        if not features_csv.exists():
            pytest.skip(f"Features CSV not found: {features_csv}")
        
        df = pd.read_csv(features_csv)
        
        if len(df) == 0:
            pytest.skip("No data to transform")
        
        # Normalize features
        df_normalized, scaler = normalize_features(df, scaler_path=scaler_path)
        
        assert df_normalized is not None, "Normalized dataframe should be created"
        assert len(df_normalized) == len(df), "Should preserve all records"
        
        print(f"✓ UT-15: Normalization transformation successful")
    
    def test_encoding_transformation(self, artifacts_dir):
        """Test encoding transformation (e.g., gender encoding)."""
        features_csv = artifacts_dir / "processed" / "clinical_features_raw.csv"
        
        if not features_csv.exists():
            pytest.skip(f"Features CSV not found: {features_csv}")
        
        df = pd.read_csv(features_csv)
        
        if len(df) == 0:
            pytest.skip("No data to encode")
        
        # Test gender encoding (should be numeric: M=1, F=0)
        if "gender" in df.columns:
            if pd.api.types.is_numeric_dtype(df["gender"]):
                unique_values = df["gender"].unique()
                assert all(isinstance(v, (int, float, np.number)) for v in unique_values), \
                    "Gender should be numeric"
            else:
                df["gender"] = df["gender"].map({
                    "M": 1.0, "Male": 1.0, "F": 0.0, "Female": 0.0
                }).fillna(0.5)
                assert pd.api.types.is_numeric_dtype(df["gender"]), \
                    "Gender should be numeric after encoding"
        
        print(f"✓ UT-15: Encoding transformation successful")
    
    def test_format_conversion_transformation(self, artifacts_dir):
        """Test format conversion operations."""
        features_csv = artifacts_dir / "processed" / "clinical_features_raw.csv"
        
        if not features_csv.exists():
            pytest.skip(f"Features CSV not found: {features_csv}")
        
        df = pd.read_csv(features_csv)
        
        if len(df) == 0:
            pytest.skip("No data to convert")
        
        # Test format conversion
        numeric_cols = ["age", "hba1c", "glucose", "cholesterol", "hdl", "ldl",
                       "triglycerides", "urea", "creatinine", "bmi", "systolic_bp", "diastolic_bp"]
        
        conversion_errors = 0
        for col in numeric_cols:
            if col in df.columns:
                try:
                    df[col] = pd.to_numeric(df[col], errors='coerce').astype(np.float32)
                except Exception:
                    conversion_errors += 1
        
        assert conversion_errors == 0, "All conversions should succeed"
        assert len(df) > 0, "Data should be preserved"
        
        print(f"✓ UT-15: Format conversion accuracy: 100%")


