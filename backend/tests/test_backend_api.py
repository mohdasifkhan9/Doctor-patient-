import pytest
import requests
import os
import uuid

# Get backend URL from environment
# Read from frontend/.env file since EXPO_PUBLIC_BACKEND_URL is frontend-specific
def get_backend_url():
    env_path = '/app/frontend/.env'
    if os.path.exists(env_path):
        with open(env_path, 'r') as f:
            for line in f:
                if line.startswith('EXPO_PUBLIC_BACKEND_URL='):
                    return line.split('=', 1)[1].strip()
    return 'https://doctor-voice-notes-1.preview.emergentagent.com'

BASE_URL = get_backend_url()

# Test data storage
test_data = {
    'token': None,
    'user_id': None,
    'patient_id': None,
    'consultation_id': None
}

class TestHealthAndAuth:
    """Health check and authentication endpoint tests"""

    def test_health_check(self, api_client):
        """Test API health check"""
        response = api_client.get(f"{BASE_URL}/api/")
        assert response.status_code == 200, f"Health check failed: {response.text}"
        data = response.json()
        assert "message" in data
        assert "MediScribe" in data["message"]
        print(f"✓ Health check passed: {data}")

    def test_user_registration(self, api_client):
        """Test user registration"""
        unique_email = f"test_{uuid.uuid4().hex[:8]}@doctor.com"
        payload = {
            "email": unique_email,
            "password": "test123",
            "name": "Dr. Test User",
            "role": "doctor",
            "specialty": "General Medicine",
            "language_preference": "en"
        }
        response = api_client.post(f"{BASE_URL}/api/auth/register", json=payload)
        assert response.status_code == 200, f"Registration failed: {response.text}"
        
        data = response.json()
        assert "token" in data, "Token missing in registration response"
        assert "user" in data, "User data missing in registration response"
        assert data["user"]["email"] == unique_email
        assert data["user"]["name"] == "Dr. Test User"
        
        # Store for subsequent tests
        test_data['token'] = data['token']
        test_data['user_id'] = data['user']['user_id']
        print(f"✓ User registration passed: {data['user']['email']}")

    def test_user_login_existing(self, api_client):
        """Test login with existing test user"""
        payload = {
            "email": "test@doctor.com",
            "password": "test123"
        }
        response = api_client.post(f"{BASE_URL}/api/auth/login", json=payload)
        
        if response.status_code == 401:
            # User doesn't exist, create it
            register_payload = {
                "email": "test@doctor.com",
                "password": "test123",
                "name": "Test Doctor",
                "role": "doctor"
            }
            reg_response = api_client.post(f"{BASE_URL}/api/auth/register", json=register_payload)
            if reg_response.status_code == 200:
                response = api_client.post(f"{BASE_URL}/api/auth/login", json=payload)
        
        assert response.status_code == 200, f"Login failed: {response.text}"
        data = response.json()
        assert "token" in data
        assert "user" in data
        print(f"✓ User login passed: {data['user']['email']}")

    def test_auth_me_endpoint(self, api_client):
        """Test /auth/me endpoint with Bearer token"""
        if not test_data['token']:
            pytest.skip("No token available from registration")
        
        headers = {"Authorization": f"Bearer {test_data['token']}"}
        response = api_client.get(f"{BASE_URL}/api/auth/me", headers=headers)
        assert response.status_code == 200, f"/auth/me failed: {response.text}"
        
        data = response.json()
        assert "user_id" in data
        assert "email" in data
        assert "name" in data
        assert data['user_id'] == test_data['user_id']
        print(f"✓ Auth /me endpoint passed: {data['email']}")


class TestPatientCRUD:
    """Patient CRUD operations tests"""

    def test_create_patient_with_weight(self, api_client):
        """Test patient creation with weight field and verify persistence"""
        if not test_data['token']:
            pytest.skip("No token available")
        
        headers = {"Authorization": f"Bearer {test_data['token']}"}
        payload = {
            "name": "TEST_Patient_John_Doe",
            "age": 35,
            "gender": "Male",
            "phone": "+91 9876543210",
            "blood_group": "O+",
            "weight": 70.5,
            "allergies": ["Penicillin", "Sulfa drugs"],
            "medical_history_notes": "Test patient for automated testing - diabetes, hypertension"
        }
        
        # Create patient
        response = api_client.post(f"{BASE_URL}/api/patients", json=payload, headers=headers)
        assert response.status_code == 200, f"Patient creation failed: {response.text}"
        
        created_patient = response.json()
        assert created_patient["name"] == payload["name"]
        assert created_patient["age"] == payload["age"]
        assert created_patient["gender"] == payload["gender"]
        assert created_patient["weight"] == payload["weight"], "Weight field not returned"
        assert created_patient["allergies"] == payload["allergies"]
        assert "patient_id" in created_patient
        
        test_data['patient_id'] = created_patient['patient_id']
        print(f"✓ Patient created with weight: {created_patient['name']} (ID: {created_patient['patient_id']}, Weight: {created_patient['weight']}kg)")
        
        # Verify persistence with GET
        get_response = api_client.get(f"{BASE_URL}/api/patients/{created_patient['patient_id']}", headers=headers)
        assert get_response.status_code == 200, f"Patient GET failed: {get_response.text}"
        
        fetched_patient = get_response.json()
        assert fetched_patient['patient_id'] == created_patient['patient_id']
        assert fetched_patient['name'] == payload['name']
        assert fetched_patient['weight'] == payload['weight'], "Weight not persisted"
        print(f"✓ Patient persistence verified: {fetched_patient['name']} with weight {fetched_patient['weight']}kg")

    def test_list_patients(self, api_client):
        """Test listing patients"""
        if not test_data['token']:
            pytest.skip("No token available")
        
        headers = {"Authorization": f"Bearer {test_data['token']}"}
        response = api_client.get(f"{BASE_URL}/api/patients", headers=headers)
        assert response.status_code == 200, f"Patient list failed: {response.text}"
        
        patients = response.json()
        assert isinstance(patients, list)
        print(f"✓ Patient list retrieved: {len(patients)} patients")


class TestConsultationAndDashboard:
    """Consultation and dashboard tests"""

    def test_dashboard_stats(self, api_client):
        """Test dashboard stats endpoint"""
        if not test_data['token']:
            pytest.skip("No token available")
        
        headers = {"Authorization": f"Bearer {test_data['token']}"}
        response = api_client.get(f"{BASE_URL}/api/dashboard/stats", headers=headers)
        assert response.status_code == 200, f"Dashboard stats failed: {response.text}"
        
        stats = response.json()
        assert "total_patients" in stats
        assert "total_consultations" in stats
        assert "total_prescriptions" in stats
        assert "today_consultations" in stats
        assert "recent_consultations" in stats
        assert "doctor_name" in stats
        print(f"✓ Dashboard stats: {stats['total_patients']} patients, {stats['total_consultations']} consultations")

    def test_create_consultation(self, api_client):
        """Test consultation creation"""
        if not test_data['token'] or not test_data['patient_id']:
            pytest.skip("No token or patient_id available")
        
        headers = {"Authorization": f"Bearer {test_data['token']}"}
        payload = {
            "patient_id": test_data['patient_id'],
            "language": "en",
            "consent_given": True
        }
        
        response = api_client.post(f"{BASE_URL}/api/consultations", json=payload, headers=headers)
        assert response.status_code == 200, f"Consultation creation failed: {response.text}"
        
        consultation = response.json()
        assert "consultation_id" in consultation
        assert consultation["patient_id"] == test_data['patient_id']
        assert consultation["language"] == "en"
        assert consultation["status"] == "in_progress"
        
        test_data['consultation_id'] = consultation['consultation_id']
        print(f"✓ Consultation created: {consultation['consultation_id']}")

    def test_list_consultations(self, api_client):
        """Test listing consultations"""
        if not test_data['token']:
            pytest.skip("No token available")
        
        headers = {"Authorization": f"Bearer {test_data['token']}"}
        response = api_client.get(f"{BASE_URL}/api/consultations", headers=headers)
        assert response.status_code == 200, f"Consultation list failed: {response.text}"
        
        consultations = response.json()
        assert isinstance(consultations, list)
        print(f"✓ Consultation list retrieved: {len(consultations)} consultations")


class TestAIEndpoints:
    """AI feature endpoint tests - NEW FEATURES"""

    def test_predict_disease(self, api_client):
        """Test POST /api/ai/predict-disease endpoint"""
        if not test_data['token'] or not test_data['patient_id']:
            pytest.skip("No token or patient_id available")
        
        headers = {"Authorization": f"Bearer {test_data['token']}"}
        payload = {
            "symptoms": "Patient complains of fever (102F), severe headache, body aches, and fatigue for 3 days. Also experiencing chills and loss of appetite.",
            "patient_info": {
                "age": 35,
                "gender": "Male",
                "allergies": ["Penicillin"],
                "medical_history_notes": "diabetes, hypertension"
            }
        }
        
        response = api_client.post(f"{BASE_URL}/api/ai/predict-disease", json=payload, headers=headers)
        assert response.status_code == 200, f"Disease prediction failed: {response.text}"
        
        data = response.json()
        # Validate structure
        assert "predicted_conditions" in data, "predicted_conditions missing"
        assert "severity" in data, "severity missing"
        assert "severity_reasoning" in data, "severity_reasoning missing"
        assert "red_flags" in data, "red_flags missing"
        
        # Validate predicted_conditions
        assert isinstance(data["predicted_conditions"], list), "predicted_conditions should be list"
        if len(data["predicted_conditions"]) > 0:
            condition = data["predicted_conditions"][0]
            assert "condition" in condition
            assert "confidence" in condition
            assert "reasoning" in condition
            assert isinstance(condition["confidence"], (int, float))
            print(f"✓ Disease prediction passed: {len(data['predicted_conditions'])} conditions predicted")
            print(f"  Top condition: {condition['condition']} ({condition['confidence']}% confidence)")
        
        # Validate severity
        assert data["severity"] in ["mild", "moderate", "severe", "emergency"], f"Invalid severity: {data['severity']}"
        print(f"  Severity: {data['severity']}")
        
        # Validate red_flags
        assert isinstance(data["red_flags"], list)
        if len(data["red_flags"]) > 0:
            print(f"  Red flags detected: {len(data['red_flags'])}")

    def test_smart_prescription_check(self, api_client):
        """Test POST /api/ai/smart-prescription endpoint"""
        if not test_data['token'] or not test_data['patient_id']:
            pytest.skip("No token or patient_id available")
        
        headers = {"Authorization": f"Bearer {test_data['token']}"}
        payload = {
            "medications": [
                {"medication": "Amoxicillin", "dosage": "500mg", "frequency": "3 times daily", "duration": "7 days"},
                {"medication": "Ibuprofen", "dosage": "400mg", "frequency": "as needed", "duration": "5 days"},
                {"medication": "Metformin", "dosage": "500mg", "frequency": "twice daily", "duration": "ongoing"}
            ],
            "patient_id": test_data['patient_id']
        }
        
        response = api_client.post(f"{BASE_URL}/api/ai/smart-prescription", json=payload, headers=headers)
        assert response.status_code == 200, f"Smart prescription check failed: {response.text}"
        
        data = response.json()
        # Validate structure
        assert "drug_interactions" in data
        assert "allergy_alerts" in data
        assert "dose_recommendations" in data
        assert "generic_alternatives" in data
        assert "overall_safety_score" in data
        
        # Validate types
        assert isinstance(data["drug_interactions"], list)
        assert isinstance(data["allergy_alerts"], list)
        assert isinstance(data["dose_recommendations"], list)
        assert isinstance(data["generic_alternatives"], list)
        
        print(f"✓ Smart prescription check passed:")
        print(f"  Safety Score: {data['overall_safety_score']}/100")
        print(f"  Drug interactions: {len(data['drug_interactions'])}")
        print(f"  Allergy alerts: {len(data['allergy_alerts'])}")
        print(f"  Dose recommendations: {len(data['dose_recommendations'])}")
        print(f"  Generic alternatives: {len(data['generic_alternatives'])}")
        
        # Check for allergy alerts (Penicillin allergy should trigger with Amoxicillin)
        if len(data["allergy_alerts"]) > 0:
            alert = data["allergy_alerts"][0]
            assert "medication" in alert
            assert "allergen" in alert
            assert "severity" in alert
            print(f"  ⚠ Allergy detected: {alert['medication']} matches {alert['allergen']}")

    def test_enhanced_clinical_record_generation(self, api_client):
        """Test enhanced POST /api/ai/generate-clinical-record with differential diagnoses, severity, red flags"""
        if not test_data['token']:
            pytest.skip("No token available")
        
        headers = {"Authorization": f"Bearer {test_data['token']}"}
        payload = {
            "transcript": """Doctor: Hello, what brings you in today?
Patient: I've been having severe chest pain for the past 2 hours. It feels like pressure and tightness.
Doctor: Where exactly is the pain?
Patient: In the center of my chest, and it's radiating to my left arm.
Doctor: Any shortness of breath, sweating, or nausea?
Patient: Yes, I'm sweating a lot and feeling nauseous. I also feel dizzy.
Doctor: Any history of heart disease or high blood pressure?
Patient: My father had a heart attack at 55. I have been diagnosed with high blood pressure but haven't been taking my medication regularly.
Doctor: Are you experiencing any difficulty breathing?
Patient: Yes, a bit. It's hard to catch my breath.""",
            "language": "en",
            "patient_info": {
                "name": "TEST_Patient_John_Doe",
                "age": 35,
                "gender": "Male",
                "blood_group": "O+",
                "allergies": ["Penicillin"]
            }
        }
        
        response = api_client.post(f"{BASE_URL}/api/ai/generate-clinical-record", json=payload, headers=headers)
        assert response.status_code == 200, f"Clinical record generation failed: {response.text}"
        
        data = response.json()
        assert "clinical_record" in data
        
        cr = data["clinical_record"]
        # Validate basic fields
        assert "chief_complaint" in cr
        assert "diagnosis" in cr
        
        # Validate NEW fields
        assert "differential_diagnoses" in cr, "differential_diagnoses missing"
        assert "severity" in cr, "severity missing"
        assert "severity_reasoning" in cr, "severity_reasoning missing"
        assert "red_flags" in cr, "red_flags missing"
        
        # Validate differential_diagnoses structure
        assert isinstance(cr["differential_diagnoses"], list)
        assert len(cr["differential_diagnoses"]) >= 3, "Should have at least 3 differential diagnoses"
        
        for dx in cr["differential_diagnoses"]:
            assert "condition" in dx
            assert "confidence" in dx
            assert "reasoning" in dx
            assert isinstance(dx["confidence"], (int, float))
            assert 0 <= dx["confidence"] <= 100
        
        print(f"✓ Enhanced clinical record generated:")
        print(f"  Chief Complaint: {cr['chief_complaint'][:50]}...")
        print(f"  Differential Diagnoses: {len(cr['differential_diagnoses'])}")
        for i, dx in enumerate(cr['differential_diagnoses'][:3], 1):
            print(f"    {i}. {dx['condition']} ({dx['confidence']}%)")
        
        # Validate severity
        assert cr["severity"] in ["mild", "moderate", "severe", "emergency"], f"Invalid severity: {cr['severity']}"
        print(f"  Severity: {cr['severity']}")
        print(f"  Severity Reasoning: {cr['severity_reasoning'][:80]}...")
        
        # Validate red_flags (should have red flags for chest pain case)
        assert isinstance(cr["red_flags"], list)
        print(f"  Red Flags: {len(cr['red_flags'])}")
        if len(cr["red_flags"]) > 0:
            for flag in cr["red_flags"]:
                assert "flag" in flag
                assert "urgency" in flag
                print(f"    ⚠ {flag['flag']} (Urgency: {flag['urgency']})")


class TestCleanup:
    """Cleanup test data"""

    def test_cleanup_patient(self, api_client):
        """Clean up test patient"""
        if not test_data['token'] or not test_data['patient_id']:
            pytest.skip("No cleanup needed")
        
        # Note: The API doesn't have a DELETE endpoint for patients
        # This is just a marker test - cleanup would need to be done via MongoDB
        print(f"✓ Test completed with patient_id: {test_data['patient_id']}")
