"""
Clinical Feature Extraction from Neo4j.

This module extracts numeric clinical features from Neo4j using Cypher queries.
Features are normalized using StandardScaler.

NO CSVs, NO RDF parsing - all data from Neo4j.
"""

import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
import pickle

# Use relative imports
from ..data.neo4j_loader import Neo4jClient, create_neo4j_client


def extract_numeric_features(client: Neo4jClient, patient_ids: Optional[List[str]] = None) -> pd.DataFrame:
    """
    Extract numeric clinical features from Neo4j for all patients or specified patients.
    
    Features extracted:
    - Demographics: age, sex, income, education
    - Lab tests: HbA1c, glucose, cholesterol, HDL, LDL, TG, urea, creatinine
    - Vitals: BMI, systolic BP, diastolic BP, heart rate
    - Lifestyle: activity duration, meal calories, sleep duration
    
    Args:
        client: Neo4jClient instance
        patient_ids: Optional list of patient IDs to extract (None = all patients)
    
    Returns:
        DataFrame with patient_id and extracted features
    """
    print("Extracting numeric features from Neo4j...")
    
    # Build patient filter
    patient_filter = ""
    params = {}
    if patient_ids:
        patient_filter = "AND p.ns0__patientID IN $patient_ids"
        params["patient_ids"] = patient_ids
    
    # Comprehensive feature extraction query (using actual Neo4j schema with ns0__ prefix)
    query = f"""
    MATCH (p:ns0__Patient)
    WHERE p.ns0__patientID IS NOT NULL {patient_filter}
    OPTIONAL MATCH (p)-[:ns0__hasDemographics]->(d:ns0__Demographics)
    OPTIONAL MATCH (p)-[:ns0__hasLabTest]->(l:ns0__LabTest)
    OPTIONAL MATCH (p)-[:ns0__hasVitalSign]->(v:ns0__VitalSign)
    OPTIONAL MATCH (p)-[:ns0__hasActivityEvent]->(ae:ns0__ActivityEvent)
    OPTIONAL MATCH (p)-[:ns0__hasMealEvent]->(me:ns0__MealEvent)
    WITH p, d, collect(DISTINCT l) as labs, collect(DISTINCT v) as vitals, 
         collect(DISTINCT ae) as activities, collect(DISTINCT me) as meals
    RETURN 
        p.ns0__patientID as patient_id,
        id(p) as patient_node_id,
        
        // Demographics
        d.ns0__Age_value as age,
        d.ns0__gender as gender,
        
        // Lab tests (take latest or average if multiple)
        [l in labs WHERE l.ns0__hba1c_value IS NOT NULL | l.ns0__hba1c_value][0] as hba1c,
        [l in labs WHERE l.ns0__glucose_value IS NOT NULL | l.ns0__glucose_value][0] as glucose,
        [l in labs WHERE l.ns0__cholesterol_total_value IS NOT NULL | l.ns0__cholesterol_total_value][0] as cholesterol,
        [l in labs WHERE l.ns0__hdl_value IS NOT NULL | l.ns0__hdl_value][0] as hdl,
        [l in labs WHERE l.ns0__ldl_value IS NOT NULL | l.ns0__ldl_value][0] as ldl,
        [l in labs WHERE l.ns0__triglyceride_value IS NOT NULL | l.ns0__triglyceride_value][0] as triglycerides,
        [l in labs WHERE l.ns0__urea_value IS NOT NULL | l.ns0__urea_value][0] as urea,
        [l in labs WHERE l.ns0__creatinine_value IS NOT NULL | l.ns0__creatinine_value][0] as creatinine,
        
        // Vitals
        [v in vitals WHERE v.ns0__bmi_value IS NOT NULL | v.ns0__bmi_value][0] as bmi,
        [v in vitals WHERE v.ns0__systolic_value IS NOT NULL | v.ns0__systolic_value][0] as systolic_bp,
        [v in vitals WHERE v.ns0__diastolic_value IS NOT NULL | v.ns0__diastolic_value][0] as diastolic_bp,
        
        // Lifestyle aggregates
        [ae in activities WHERE ae.ns0__duration_seconds IS NOT NULL | 
          ae.ns0__duration_seconds] as activity_durations,
        [ae in activities WHERE ae.ns0__active_kcal_value IS NOT NULL | 
          ae.ns0__active_kcal_value] as activity_calories,
        [me in meals WHERE me.ns0__carbs_g IS NOT NULL | me.ns0__carbs_g] as meal_carbs,
        [me in meals WHERE me.ns0__fat_g IS NOT NULL | me.ns0__fat_g] as meal_fats,
        [me in meals WHERE me.ns0__prot_g IS NOT NULL | me.ns0__prot_g] as meal_proteins,
        
        // Label
        p.ns0__hasDiabetesClass as diabetes_label
    """
    
    results = client._run_query(query, params)
    
    # Convert to DataFrame
    features_list = []
    for record in results:
        # Convert gender to numeric (M=1, F=0, other=0.5)
        gender_val = record.get("gender")
        gender_numeric = None
        if gender_val:
            gender_str = str(gender_val).upper()
            if gender_str in ["M", "MALE"]:
                gender_numeric = 1.0
            elif gender_str in ["F", "FEMALE"]:
                gender_numeric = 0.0
            else:
                gender_numeric = 0.5
        
        feature_dict = {
            "patient_id": record["patient_id"],
            "patient_node_id": record["patient_node_id"],
            "age": _safe_float(record.get("age")),
            "gender": gender_numeric,
            "hba1c": _safe_float(record.get("hba1c")),
            "glucose": _safe_float(record.get("glucose")),
            "cholesterol": _safe_float(record.get("cholesterol")),
            "hdl": _safe_float(record.get("hdl")),
            "ldl": _safe_float(record.get("ldl")),
            "triglycerides": _safe_float(record.get("triglycerides")),
            "urea": _safe_float(record.get("urea")),
            "creatinine": _safe_float(record.get("creatinine")),
            "bmi": _safe_float(record.get("bmi")),
            "systolic_bp": _safe_float(record.get("systolic_bp")),
            "diastolic_bp": _safe_float(record.get("diastolic_bp")),
            "diabetes_label": record.get("diabetes_label"),
            # Ensure lifestyle features are always present
            "avg_activity_duration": None,
            "total_activity_duration": None,
            "avg_activity_calories": None,
            "total_activity_calories": None,
            "avg_meal_carbs": None,
            "avg_meal_fats": None,
            "avg_meal_proteins": None,
        }
        
        # Aggregate lifestyle features
        activity_durs = record.get("activity_durations", [])
        activity_cals = record.get("activity_calories", [])
        meal_carbs = record.get("meal_carbs", [])
        meal_fats = record.get("meal_fats", [])
        meal_proteins = record.get("meal_proteins", [])
        
        # Update lifestyle features (already initialized above)
        feature_dict["avg_activity_duration"] = float(np.mean(activity_durs)) if activity_durs else None
        feature_dict["total_activity_duration"] = float(np.sum(activity_durs)) if activity_durs else None
        feature_dict["avg_activity_calories"] = float(np.mean(activity_cals)) if activity_cals else None
        feature_dict["total_activity_calories"] = float(np.sum(activity_cals)) if activity_cals else None
        feature_dict["avg_meal_carbs"] = float(np.mean(meal_carbs)) if meal_carbs else None
        feature_dict["avg_meal_fats"] = float(np.mean(meal_fats)) if meal_fats else None
        feature_dict["avg_meal_proteins"] = float(np.mean(meal_proteins)) if meal_proteins else None
        
        features_list.append(feature_dict)
    
    df = pd.DataFrame(features_list)
    print(f"✓ Extracted features for {len(df)} patients")
    
    if len(df) == 0:
        print("⚠ WARNING: No patients found. Check your Neo4j schema and data.")
        # Return empty dataframe with expected columns
        return pd.DataFrame(columns=[
            "patient_id", "patient_node_id", "age", "gender", "hba1c", "glucose",
            "cholesterol", "hdl", "ldl", "triglycerides", "urea", "creatinine",
            "bmi", "systolic_bp", "diastolic_bp", "diabetes_label",
            "avg_activity_duration", "total_activity_duration",
            "avg_activity_calories", "total_activity_calories",
            "avg_meal_carbs", "avg_meal_fats", "avg_meal_proteins"
        ])
    
    return df


def _safe_float(value):
    """Safely convert value to float, return None if not possible."""
    if value is None:
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def normalize_features(
    df: pd.DataFrame,
    feature_columns: Optional[List[str]] = None,
    scaler_path: Optional[Path] = None
) -> tuple:
    """
    Normalize numeric features using StandardScaler.
    
    Args:
        df: DataFrame with features
        feature_columns: List of column names to normalize (None = all numeric columns)
        scaler_path: Optional path to save/load scaler
    
    Returns:
        Tuple of (normalized_df, scaler)
    """
    if feature_columns is None:
        # Auto-detect numeric columns (exclude patient_id, patient_node_id, labels)
        exclude_cols = {"patient_id", "patient_node_id", "diabetes_label"}
        feature_columns = [col for col in df.columns 
                          if col not in exclude_cols and df[col].dtype in [np.float64, np.int64, np.float32, np.int32]]
    
    if len(df) == 0:
        print("⚠ WARNING: Empty dataframe, cannot normalize. Returning empty dataframe.")
        return df, StandardScaler()
    
    if len(feature_columns) == 0:
        print("⚠ WARNING: No numeric features found. Returning original dataframe.")
        return df, StandardScaler()
    
    # Load existing scaler if provided (BEFORE determining feature_columns)
    scaler = None
    if scaler_path and scaler_path.exists():
        with open(scaler_path, 'rb') as f:
            scaler = pickle.load(f)
        print(f"Loaded scaler from {scaler_path}")
        
        # If scaler exists, ensure all expected features are present
        if hasattr(scaler, 'feature_names_in_'):
            expected_features = list(scaler.feature_names_in_)
            missing_features = [f for f in expected_features if f not in df.columns]
            if missing_features:
                print(f"⚠ Adding missing features: {missing_features}")
                for feat in missing_features:
                    df[feat] = np.nan  # Add missing columns with NaN
    
    # Now determine feature_columns (after adding missing features if needed)
    if scaler is not None and hasattr(scaler, 'feature_names_in_'):
        # Use the exact features the scaler expects
        feature_columns = list(scaler.feature_names_in_)
        print(f"Normalizing {len(feature_columns)} features (using scaler's expected features)...")
    else:
        # Auto-detect if no scaler or scaler doesn't have feature_names_in_
        print(f"Normalizing {len(feature_columns)} features...")
    
    # Create or use existing scaler
    if scaler is None:
        scaler = StandardScaler()
        # Fit on non-null values
        df_features = df[feature_columns].fillna(0)  # Fill NaN with 0 for scaling
        scaler.fit(df_features)
        print("✓ Fitted new scaler")
        
        # Save scaler if path provided
        if scaler_path:
            scaler_path.parent.mkdir(parents=True, exist_ok=True)
            with open(scaler_path, 'wb') as f:
                pickle.dump(scaler, f)
            print(f"✓ Saved scaler to {scaler_path}")
    
    # Ensure all expected features are present for transformation (double-check)
    if hasattr(scaler, 'feature_names_in_'):
        expected_features = list(scaler.feature_names_in_)
        missing_features = [f for f in expected_features if f not in df.columns]
        if missing_features:
            print(f"⚠ Adding missing features for transformation: {missing_features}")
            for feat in missing_features:
                df[feat] = np.nan  # Add missing columns with NaN
        # Ensure feature_columns matches exactly what scaler expects
        feature_columns = expected_features
    
    # Transform features
    df_normalized = df.copy()
    
    # Ensure we only use the features the scaler expects, in the right order
    # Reorder and select only the expected features
    if hasattr(scaler, 'feature_names_in_'):
        # Use exact feature order expected by scaler
        expected_features = list(scaler.feature_names_in_)
        # Ensure all expected features exist in df
        for feat in expected_features:
            if feat not in df_normalized.columns:
                df_normalized[feat] = np.nan
        # Select features in the exact order expected
        df_features = df_normalized[expected_features].fillna(0)
        df_normalized[expected_features] = scaler.transform(df_features)
    else:
        # Fallback if scaler doesn't have feature_names_in_
        df_features = df_normalized[feature_columns].fillna(0)
        df_normalized[feature_columns] = scaler.transform(df_features)
    
    print(f"✓ Normalized features")
    
    return df_normalized, scaler


def main():
    """Main preprocessing function."""
    import yaml
    from pathlib import Path
    
    # Load configuration
    config_path = Path(__file__).parent.parent.parent / "configs" / "ml_config.yaml"
    
    if config_path.exists():
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
            neo4j_config = config.get("neo4j", {})
    else:
        import os
        neo4j_config = {
            "uri": os.getenv("NEO4J_URI", "bolt://localhost:7687"),
            "user": os.getenv("NEO4J_USER", "neo4j"),
            "password": os.getenv("NEO4J_PASSWORD", "password"),
            "database": os.getenv("NEO4J_DATABASE", "neo4j")
        }
    
    # Create Neo4j client
    client = create_neo4j_client(neo4j_config)
    
    try:
        # Output directory
        output_dir = Path(__file__).parent.parent.parent / "data" / "ml" / "processed"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Extract features
        df = extract_numeric_features(client)
        
        # Save raw features
        raw_features_file = output_dir / "clinical_features_raw.csv"
        df.to_csv(raw_features_file, index=False)
        print(f"✓ Saved raw features to {raw_features_file}")
        
        # Normalize features
        scaler_path = output_dir / "feature_scaler.pkl"
        df_normalized, scaler = normalize_features(df, scaler_path=scaler_path)
        
        # Save normalized features
        normalized_features_file = output_dir / "clinical_features_normalized.csv"
        df_normalized.to_csv(normalized_features_file, index=False)
        print(f"✓ Saved normalized features to {normalized_features_file}")
        
        print("\n" + "="*60)
        print("Feature extraction complete!")
        print(f"  Raw features: {raw_features_file}")
        print(f"  Normalized features: {normalized_features_file}")
        print(f"  Scaler: {scaler_path}")
        print("="*60)
        
    finally:
        client.close()


if __name__ == "__main__":
    main()

