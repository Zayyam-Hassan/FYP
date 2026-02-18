"""
Quick test script for ML inference endpoint
"""
import requests
import json
import sys

API_BASE = "http://localhost:8000/api/v1"

def test_ml_inference():
    """Test ML inference endpoint"""
    
    print("=" * 60)
    print("Testing ML Inference Integration")
    print("=" * 60)
    
    # Test patient data
    patient_id = "TEST001"
    patient_data = {
        "patient_id": patient_id,
        "demographics": {
            "age": 45,
            "gender": "Male"
        },
        "lab_tests": {
            "hba1c": 6.5,
            "glucose": 120,
            "cholesterol": 200,
            "hdl": 50,
            "ldl": 130
        },
        "vital_signs": {
            "bmi": 25.3,
            "systolic_bp": 120,
            "diastolic_bp": 80
        },
        "conditions": ["Hypertension", "Type2Diabetes"]
    }
    
    # Step 1: Create test patient
    print("\n1. Creating test patient...")
    try:
        response = requests.post(
            f"{API_BASE}/patients",
            json=patient_data,
            timeout=10
        )
        if response.status_code in [200, 201]:
            print(f"   ✓ Patient created: {patient_id}")
        elif response.status_code == 409:
            print(f"   ℹ Patient already exists: {patient_id}")
        else:
            print(f"   ⚠ Patient creation: {response.status_code}")
            print(f"   Response: {response.text}")
    except requests.exceptions.ConnectionError:
        print("   ✗ ERROR: Cannot connect to server. Is it running?")
        print("   Run: cd backend && python run.py")
        return False
    except Exception as e:
        print(f"   ✗ ERROR: {e}")
        return False
    
    # Step 2: Test prediction
    print("\n2. Testing risk prediction...")
    try:
        response = requests.post(
            f"{API_BASE}/ai/predict-risk",
            json={"patient_id": patient_id},
            timeout=30
        )
        
        if response.status_code != 200:
            print(f"   ✗ ERROR: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
        
        result = response.json()
        
        print(f"   ✓ Prediction received")
        print("\n" + "=" * 60)
        print("PREDICTION RESULTS")
        print("=" * 60)
        print(f"Patient ID:     {result['patient_id']}")
        print(f"Risk Score:     {result['risk_score']:.3f}")
        print(f"Risk Class:     {result['risk_class'].upper()}")
        print(f"Confidence:     {result['confidence']:.3f}")
        print(f"Model Version:  {result.get('model_version', 'unknown')}")
        print(f"\nClinical Summary:")
        print(f"  {result['clinical_summary']}")
        print(f"\nRecommendations:")
        for i, rec in enumerate(result['recommendations'], 1):
            print(f"  {i}. {rec}")
        print(f"\nFactors:")
        for factor_type, factors in result['factors'].items():
            if factors:
                print(f"  {factor_type}: {', '.join(factors)}")
        
        # Check if using real ML
        model_version = result.get('model_version', '')
        if 'rgcn' in model_version.lower():
            print("\n" + "=" * 60)
            print("✅ SUCCESS: Real ML inference is working!")
            print("=" * 60)
        elif 'fallback' in model_version.lower():
            print("\n" + "=" * 60)
            print("⚠️  WARNING: Using fallback (mock) prediction")
            print("   Check server logs for ML loading errors")
            print("=" * 60)
        else:
            print("\n" + "=" * 60)
            print("⚠️  WARNING: Unknown model version")
            print("=" * 60)
        
        return True
        
    except requests.exceptions.Timeout:
        print("   ✗ ERROR: Request timed out (ML inference may be slow)")
        return False
    except Exception as e:
        print(f"   ✗ ERROR: {e}")
        return False

if __name__ == "__main__":
    success = test_ml_inference()
    sys.exit(0 if success else 1)






