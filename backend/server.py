from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, UploadFile, File, Form
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
import bcrypt
import jwt
from datetime import datetime, timezone, timedelta
import json
import httpx
import tempfile

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Config
JWT_SECRET = os.environ.get('JWT_SECRET', 'mediscribe_default_secret')
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY', '')

app = FastAPI()
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ============ MODELS ============

class UserRegister(BaseModel):
    email: str
    password: str
    name: str
    role: str = "doctor"
    specialty: Optional[str] = None
    language_preference: str = "en"

class UserLogin(BaseModel):
    email: str
    password: str

class UserResponse(BaseModel):
    user_id: str
    email: str
    name: str
    role: str
    specialty: Optional[str] = None
    language_preference: str = "en"
    picture: Optional[str] = None

class PatientCreate(BaseModel):
    name: str
    age: int
    gender: str
    phone: Optional[str] = None
    email: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: Optional[List[str]] = []
    medical_history_notes: Optional[str] = None

class PatientResponse(BaseModel):
    patient_id: str
    doctor_id: str
    name: str
    age: int
    gender: str
    phone: Optional[str] = None
    email: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: List[str] = []
    medical_history_notes: Optional[str] = None
    created_at: str
    consultation_count: int = 0

class ConsultationCreate(BaseModel):
    patient_id: str
    language: str = "en"
    consent_given: bool = False

class ClinicalRecord(BaseModel):
    chief_complaint: str = ""
    history_of_present_illness: str = ""
    past_medical_history: str = ""
    examination_findings: str = ""
    diagnosis: str = ""
    prescription: List[dict] = []
    follow_up: str = ""
    additional_notes: str = ""

class ConsultationResponse(BaseModel):
    consultation_id: str
    doctor_id: str
    patient_id: str
    patient_name: Optional[str] = None
    date: str
    transcript: str = ""
    clinical_record: Optional[ClinicalRecord] = None
    language: str = "en"
    status: str = "in_progress"
    consent_given: bool = False
    created_at: str

class PrescriptionResponse(BaseModel):
    prescription_id: str
    consultation_id: str
    doctor_id: str
    patient_id: str
    patient_name: str = ""
    doctor_name: str = ""
    medications: List[dict] = []
    instructions: str = ""
    diagnosis: str = ""
    follow_up_date: Optional[str] = None
    generated_at: str

# ============ AUTH HELPERS ============

def create_jwt_token(user_id: str) -> str:
    payload = {
        "user_id": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(days=7)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

def verify_jwt_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload.get("user_id")
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

async def get_current_user(request: Request) -> dict:
    # Check cookie first
    session_token = request.cookies.get("session_token")
    if session_token:
        session = await db.user_sessions.find_one({"session_token": session_token}, {"_id": 0})
        if session:
            expires_at = session.get("expires_at")
            if isinstance(expires_at, str):
                expires_at = datetime.fromisoformat(expires_at)
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at > datetime.now(timezone.utc):
                user = await db.users.find_one({"user_id": session["user_id"]}, {"_id": 0})
                if user:
                    return user

    # Check Authorization header
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
        # Try JWT first
        user_id = verify_jwt_token(token)
        if user_id:
            user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
            if user:
                return user
        # Try session token
        session = await db.user_sessions.find_one({"session_token": token}, {"_id": 0})
        if session:
            expires_at = session.get("expires_at")
            if isinstance(expires_at, str):
                expires_at = datetime.fromisoformat(expires_at)
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at > datetime.now(timezone.utc):
                user = await db.users.find_one({"user_id": session["user_id"]}, {"_id": 0})
                if user:
                    return user

    raise HTTPException(status_code=401, detail="Not authenticated")

# ============ AUTH ROUTES ============

@api_router.post("/auth/register")
async def register(data: UserRegister):
    existing = await db.users.find_one({"email": data.email}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    hashed_pw = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode()
    user_id = f"user_{uuid.uuid4().hex[:12]}"

    user_doc = {
        "user_id": user_id,
        "email": data.email,
        "password_hash": hashed_pw,
        "name": data.name,
        "role": data.role,
        "specialty": data.specialty,
        "language_preference": data.language_preference,
        "picture": None,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.users.insert_one(user_doc)

    token = create_jwt_token(user_id)
    return {
        "token": token,
        "user": {
            "user_id": user_id,
            "email": data.email,
            "name": data.name,
            "role": data.role,
            "specialty": data.specialty,
            "language_preference": data.language_preference
        }
    }

@api_router.post("/auth/login")
async def login(data: UserLogin):
    user = await db.users.find_one({"email": data.email}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not bcrypt.checkpw(data.password.encode(), user["password_hash"].encode()):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_jwt_token(user["user_id"])
    return {
        "token": token,
        "user": {
            "user_id": user["user_id"],
            "email": user["email"],
            "name": user["name"],
            "role": user["role"],
            "specialty": user.get("specialty"),
            "language_preference": user.get("language_preference", "en")
        }
    }

@api_router.get("/auth/session")
async def google_auth_session(session_id: str, response: Response):
    """Exchange Emergent OAuth session_id for user data"""
    async with httpx.AsyncClient() as http_client:
        resp = await http_client.get(
            "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
            headers={"X-Session-ID": session_id}
        )
        if resp.status_code != 200:
            raise HTTPException(status_code=401, detail="Invalid session")
        session_data = resp.json()

    email = session_data["email"]
    name = session_data.get("name", "")
    picture = session_data.get("picture", "")
    session_token = session_data.get("session_token", f"st_{uuid.uuid4().hex}")

    # Upsert user
    existing = await db.users.find_one({"email": email}, {"_id": 0})
    if existing:
        user_id = existing["user_id"]
        await db.users.update_one({"email": email}, {"$set": {"name": name, "picture": picture}})
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({
            "user_id": user_id,
            "email": email,
            "name": name,
            "role": "doctor",
            "specialty": None,
            "language_preference": "en",
            "picture": picture,
            "password_hash": "",
            "created_at": datetime.now(timezone.utc).isoformat()
        })

    # Store session
    await db.user_sessions.insert_one({
        "session_token": session_token,
        "user_id": user_id,
        "expires_at": datetime.now(timezone.utc) + timedelta(days=7),
        "created_at": datetime.now(timezone.utc).isoformat()
    })

    response.set_cookie(
        key="session_token",
        value=session_token,
        path="/",
        secure=True,
        httponly=True,
        samesite="none",
        max_age=7 * 24 * 3600
    )

    return {
        "token": session_token,
        "user": {
            "user_id": user_id,
            "email": email,
            "name": name,
            "role": existing.get("role", "doctor") if existing else "doctor",
            "specialty": existing.get("specialty") if existing else None,
            "language_preference": existing.get("language_preference", "en") if existing else "en",
            "picture": picture
        }
    }

@api_router.get("/auth/me")
async def get_me(request: Request):
    user = await get_current_user(request)
    return {
        "user_id": user["user_id"],
        "email": user["email"],
        "name": user["name"],
        "role": user.get("role", "doctor"),
        "specialty": user.get("specialty"),
        "language_preference": user.get("language_preference", "en"),
        "picture": user.get("picture")
    }

@api_router.post("/auth/logout")
async def logout(request: Request, response: Response):
    session_token = request.cookies.get("session_token")
    if session_token:
        await db.user_sessions.delete_one({"session_token": session_token})
    response.delete_cookie("session_token", path="/")
    return {"message": "Logged out"}

# ============ PATIENT ROUTES ============

@api_router.post("/patients")
async def create_patient(data: PatientCreate, request: Request):
    user = await get_current_user(request)
    patient_id = f"pat_{uuid.uuid4().hex[:12]}"
    patient_doc = {
        "patient_id": patient_id,
        "doctor_id": user["user_id"],
        "name": data.name,
        "age": data.age,
        "gender": data.gender,
        "phone": data.phone,
        "email": data.email,
        "blood_group": data.blood_group,
        "allergies": data.allergies or [],
        "medical_history_notes": data.medical_history_notes,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "consultation_count": 0
    }
    await db.patients.insert_one(patient_doc)
    return {k: v for k, v in patient_doc.items() if k != "_id"}

@api_router.get("/patients")
async def list_patients(request: Request):
    user = await get_current_user(request)
    patients = await db.patients.find(
        {"doctor_id": user["user_id"]}, {"_id": 0}
    ).sort("created_at", -1).to_list(500)
    return patients

@api_router.get("/patients/{patient_id}")
async def get_patient(patient_id: str, request: Request):
    user = await get_current_user(request)
    patient = await db.patients.find_one(
        {"patient_id": patient_id, "doctor_id": user["user_id"]}, {"_id": 0}
    )
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    # Get consultation count
    count = await db.consultations.count_documents({"patient_id": patient_id})
    patient["consultation_count"] = count
    return patient

@api_router.put("/patients/{patient_id}")
async def update_patient(patient_id: str, data: PatientCreate, request: Request):
    user = await get_current_user(request)
    result = await db.patients.update_one(
        {"patient_id": patient_id, "doctor_id": user["user_id"]},
        {"$set": {
            "name": data.name, "age": data.age, "gender": data.gender,
            "phone": data.phone, "email": data.email,
            "blood_group": data.blood_group, "allergies": data.allergies or [],
            "medical_history_notes": data.medical_history_notes
        }}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Patient not found")
    patient = await db.patients.find_one({"patient_id": patient_id}, {"_id": 0})
    return patient

# ============ CONSULTATION ROUTES ============

@api_router.post("/consultations")
async def create_consultation(data: ConsultationCreate, request: Request):
    user = await get_current_user(request)
    consultation_id = f"cons_{uuid.uuid4().hex[:12]}"

    # Get patient name
    patient = await db.patients.find_one({"patient_id": data.patient_id}, {"_id": 0})
    patient_name = patient["name"] if patient else "Unknown"

    doc = {
        "consultation_id": consultation_id,
        "doctor_id": user["user_id"],
        "patient_id": data.patient_id,
        "patient_name": patient_name,
        "date": datetime.now(timezone.utc).isoformat(),
        "transcript": "",
        "clinical_record": None,
        "language": data.language,
        "status": "in_progress",
        "consent_given": data.consent_given,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.consultations.insert_one(doc)

    # Increment patient consultation count
    await db.patients.update_one(
        {"patient_id": data.patient_id},
        {"$inc": {"consultation_count": 1}}
    )

    return {k: v for k, v in doc.items() if k != "_id"}

@api_router.get("/consultations")
async def list_consultations(request: Request, patient_id: Optional[str] = None):
    user = await get_current_user(request)
    query = {"doctor_id": user["user_id"]}
    if patient_id:
        query["patient_id"] = patient_id
    consultations = await db.consultations.find(query, {"_id": 0}).sort("created_at", -1).to_list(500)
    return consultations

@api_router.get("/consultations/{consultation_id}")
async def get_consultation(consultation_id: str, request: Request):
    user = await get_current_user(request)
    cons = await db.consultations.find_one(
        {"consultation_id": consultation_id, "doctor_id": user["user_id"]}, {"_id": 0}
    )
    if not cons:
        raise HTTPException(status_code=404, detail="Consultation not found")
    return cons

@api_router.put("/consultations/{consultation_id}")
async def update_consultation(consultation_id: str, request: Request):
    user = await get_current_user(request)
    body = await request.json()
    update_fields = {}
    for field in ["transcript", "clinical_record", "status", "consent_given"]:
        if field in body:
            update_fields[field] = body[field]
    if not update_fields:
        raise HTTPException(status_code=400, detail="No fields to update")
    result = await db.consultations.update_one(
        {"consultation_id": consultation_id, "doctor_id": user["user_id"]},
        {"$set": update_fields}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Consultation not found")
    cons = await db.consultations.find_one({"consultation_id": consultation_id}, {"_id": 0})
    return cons

# ============ AI ROUTES ============

@api_router.post("/ai/transcribe")
async def transcribe_audio(request: Request, audio: UploadFile = File(...), language: str = Form("en")):
    user = await get_current_user(request)
    try:
        from emergentintegrations.llm.openai import OpenAISpeechToText
        stt = OpenAISpeechToText(api_key=EMERGENT_LLM_KEY)

        # Save uploaded audio to temp file
        audio_content = await audio.read()
        suffix = ".webm"
        if audio.filename:
            suffix = Path(audio.filename).suffix or ".webm"

        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_content)
            tmp_path = tmp.name

        with open(tmp_path, "rb") as audio_file:
            response = await stt.transcribe(
                file=audio_file,
                model="whisper-1",
                response_format="json",
                language=language if language != "auto" else None
            )

        os.unlink(tmp_path)
        return {"transcript": response.text, "language": language}
    except Exception as e:
        logger.error(f"Transcription error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")

@api_router.post("/ai/generate-clinical-record")
async def generate_clinical_record(request: Request):
    user = await get_current_user(request)
    body = await request.json()
    transcript = body.get("transcript", "")
    language = body.get("language", "en")
    patient_info = body.get("patient_info", {})

    if not transcript:
        raise HTTPException(status_code=400, detail="Transcript is required")

    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage

        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"clinical_{uuid.uuid4().hex[:8]}",
            system_message="""You are an expert medical AI assistant and diagnostician. Analyze the doctor-patient conversation transcript and generate a comprehensive structured clinical record with disease prediction, differential diagnoses, severity assessment, and red flag detection.

Return ONLY valid JSON with this exact structure:
{
    "chief_complaint": "primary reason for visit",
    "history_of_present_illness": "detailed HPI",
    "past_medical_history": "relevant PMH",
    "examination_findings": "any findings mentioned",
    "diagnosis": "primary diagnosis",
    "differential_diagnoses": [
        {"condition": "name", "confidence": 85, "reasoning": "brief reason"},
        {"condition": "name", "confidence": 60, "reasoning": "brief reason"},
        {"condition": "name", "confidence": 40, "reasoning": "brief reason"}
    ],
    "severity": "mild|moderate|severe|emergency",
    "severity_reasoning": "brief explanation of severity assessment",
    "red_flags": [
        {"flag": "description of critical finding", "urgency": "immediate|urgent|monitor"}
    ],
    "prescription": [
        {"medication": "name", "dosage": "amount", "frequency": "timing", "duration": "days/weeks"}
    ],
    "follow_up": "follow-up recommendations",
    "additional_notes": "any other relevant information"
}

IMPORTANT RULES:
- Provide 3-5 differential diagnoses ranked by confidence (0-100%)
- Severity MUST be one of: mild, moderate, severe, emergency
- Red flags should highlight any critical symptoms that need immediate attention (e.g., chest pain, severe headache, high fever, breathing difficulty)
- If no red flags found, return empty array
- Be medically accurate and evidence-based"""
        ).with_model("openai", "gpt-5.2")

        patient_context = ""
        if patient_info:
            patient_context = f"\nPatient Info: Name: {patient_info.get('name', 'N/A')}, Age: {patient_info.get('age', 'N/A')}, Gender: {patient_info.get('gender', 'N/A')}, Blood Group: {patient_info.get('blood_group', 'N/A')}, Known Allergies: {', '.join(patient_info.get('allergies', []))}\n"

        prompt = f"""Analyze this doctor-patient conversation and generate a comprehensive clinical record with disease prediction, differential diagnoses, severity assessment, and red flag detection.

Language of conversation: {language}
{patient_context}
Transcript:
{transcript}

Generate the clinical record in English. Include 3-5 differential diagnoses with confidence scores, severity level, and any red flags. Return ONLY the JSON object, no markdown formatting."""

        response = await chat.send_message(UserMessage(text=prompt))

        # Parse the JSON response
        response_text = response.strip()
        if response_text.startswith("```"):
            response_text = response_text.split("\n", 1)[1].rsplit("```", 1)[0].strip()

        clinical_record = json.loads(response_text)
        return {"clinical_record": clinical_record}
    except json.JSONDecodeError:
        logger.error(f"Failed to parse clinical record JSON: {response_text[:200] if 'response_text' in dir() else 'N/A'}")
        return {"clinical_record": {
            "chief_complaint": "Unable to parse - please review transcript",
            "history_of_present_illness": transcript[:500],
            "past_medical_history": "", "examination_findings": "",
            "diagnosis": "", "prescription": [], "follow_up": "", "additional_notes": ""
        }}
    except Exception as e:
        logger.error(f"Clinical record generation error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")

@api_router.post("/ai/generate-prescription")
async def generate_prescription(request: Request):
    user = await get_current_user(request)
    body = await request.json()
    consultation_id = body.get("consultation_id")

    if not consultation_id:
        raise HTTPException(status_code=400, detail="consultation_id is required")

    cons = await db.consultations.find_one(
        {"consultation_id": consultation_id, "doctor_id": user["user_id"]}, {"_id": 0}
    )
    if not cons:
        raise HTTPException(status_code=404, detail="Consultation not found")

    patient = await db.patients.find_one({"patient_id": cons["patient_id"]}, {"_id": 0})
    clinical_record = cons.get("clinical_record", {})

    prescription_id = f"rx_{uuid.uuid4().hex[:12]}"
    prescription_doc = {
        "prescription_id": prescription_id,
        "consultation_id": consultation_id,
        "doctor_id": user["user_id"],
        "patient_id": cons["patient_id"],
        "patient_name": patient["name"] if patient else "Unknown",
        "doctor_name": user["name"],
        "medications": clinical_record.get("prescription", []) if clinical_record else [],
        "instructions": clinical_record.get("additional_notes", "") if clinical_record else "",
        "diagnosis": clinical_record.get("diagnosis", "") if clinical_record else "",
        "follow_up_date": clinical_record.get("follow_up", "") if clinical_record else "",
        "generated_at": datetime.now(timezone.utc).isoformat()
    }

    await db.prescriptions.insert_one(prescription_doc)
    return {k: v for k, v in prescription_doc.items() if k != "_id"}

@api_router.get("/prescriptions/{prescription_id}")
async def get_prescription(prescription_id: str, request: Request):
    current_user = await get_current_user(request)
    rx = await db.prescriptions.find_one(
        {"prescription_id": prescription_id, "doctor_id": current_user["user_id"]}, {"_id": 0}
    )
    if not rx:
        raise HTTPException(status_code=404, detail="Prescription not found")
    return rx

@api_router.get("/prescriptions")
async def list_prescriptions(request: Request, patient_id: Optional[str] = None):
    current_user = await get_current_user(request)
    query = {"doctor_id": current_user["user_id"]}
    if patient_id:
        query["patient_id"] = patient_id
    prescriptions = await db.prescriptions.find(query, {"_id": 0}).sort("generated_at", -1).to_list(500)
    return prescriptions

# ============ DASHBOARD ROUTES ============

@api_router.get("/dashboard/stats")
async def get_dashboard_stats(request: Request):
    user = await get_current_user(request)
    doctor_id = user["user_id"]

    total_patients = await db.patients.count_documents({"doctor_id": doctor_id})
    total_consultations = await db.consultations.count_documents({"doctor_id": doctor_id})
    total_prescriptions = await db.prescriptions.count_documents({"doctor_id": doctor_id})

    # Today's consultations
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_consultations = await db.consultations.count_documents({
        "doctor_id": doctor_id,
        "created_at": {"$gte": today_start.isoformat()}
    })

    # Recent consultations
    recent = await db.consultations.find(
        {"doctor_id": doctor_id}, {"_id": 0}
    ).sort("created_at", -1).limit(5).to_list(5)

    return {
        "total_patients": total_patients,
        "total_consultations": total_consultations,
        "total_prescriptions": total_prescriptions,
        "today_consultations": today_consultations,
        "recent_consultations": recent,
        "doctor_name": user["name"]
    }

# ============ HEALTH CHECK ============

@api_router.get("/")
async def root():
    return {"message": "MediScribe AI API", "status": "running"}

# Include router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
