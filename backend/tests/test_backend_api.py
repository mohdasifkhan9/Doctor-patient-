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

    def test_create_patient(self, api_client):
        """Test patient creation and verify persistence"""
        if not test_data['token']:
            pytest.skip("No token available")
        
        headers = {"Authorization": f"Bearer {test_data['token']}"}
        payload = {
            "name": "TEST_Patient_John_Doe",
            "age": 35,
            "gender": "Male",
            "phone": "+91 9876543210",
            "blood_group": "O+",
            "allergies": ["Penicillin"],
            "medical_history_notes": "Test patient for automated testing"
        }
        
        # Create patient
        response = api_client.post(f"{BASE_URL}/api/patients", json=payload, headers=headers)
        assert response.status_code == 200, f"Patient creation failed: {response.text}"
        
        created_patient = response.json()
        assert created_patient["name"] == payload["name"]
        assert created_patient["age"] == payload["age"]
        assert created_patient["gender"] == payload["gender"]
        assert "patient_id" in created_patient
        
        test_data['patient_id'] = created_patient['patient_id']
        print(f"✓ Patient created: {created_patient['name']} (ID: {created_patient['patient_id']})")
        
        # Verify persistence with GET
        get_response = api_client.get(f"{BASE_URL}/api/patients/{created_patient['patient_id']}", headers=headers)
        assert get_response.status_code == 200, f"Patient GET failed: {get_response.text}"
        
        fetched_patient = get_response.json()
        assert fetched_patient['patient_id'] == created_patient['patient_id']
        assert fetched_patient['name'] == payload['name']
        print(f"✓ Patient persistence verified: {fetched_patient['name']}")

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


class TestCleanup:
    """Cleanup test data"""

    def test_cleanup_patient(self, api_client):
        """Clean up test patient"""
        if not test_data['token'] or not test_data['patient_id']:
            pytest.skip("No cleanup needed")
        
        # Note: The API doesn't have a DELETE endpoint for patients
        # This is just a marker test - cleanup would need to be done via MongoDB
        print(f"✓ Test completed with patient_id: {test_data['patient_id']}")
