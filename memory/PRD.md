# MediScribe AI - Product Requirements Document

## Overview
MediScribe AI is a multilingual AI-powered healthcare mobile app that records doctor-patient conversations in real time, transcribes speech from 12 Indian languages, and generates structured clinical records including diagnosis, prescriptions, and follow-up plans.

## Tech Stack
- **Frontend**: Expo React Native (SDK 54) with file-based routing
- **Backend**: FastAPI (Python) with MongoDB
- **AI**: OpenAI Whisper (STT) + GPT-5.2 (clinical record generation)
- **Auth**: JWT (email/password) + Emergent Google OAuth
- **Audio**: expo-audio for recording

## Features Implemented (MVP)

### Authentication
- JWT-based email/password registration & login
- Google OAuth via Emergent Auth (session-based)
- Secure session management with 7-day expiry
- Token stored in AsyncStorage (mobile) / cookies (web)

### Doctor Dashboard
- Welcome greeting with doctor's name/specialty
- Stats cards: Total Patients, Consultations, Today's Visits, Prescriptions
- Quick actions: New Consultation, Add Patient, View History
- Recent consultations list with status indicators
- Pull-to-refresh support

### Patient Management
- Create patients with: name, age, gender, phone, email, blood group, weight, allergies, medical history
- Patient list with search functionality
- Patient detail view with consultation history
- Gender selection chips, blood group chips

### Consultation Flow (Core Feature)
1. **Setup**: Select patient, choose language (12 Indian languages), give consent
2. **Record**: Real-time audio recording with duration display
3. **Transcribe**: AI-powered transcription via OpenAI Whisper
4. **Generate**: GPT-5.2 generates structured clinical record with:
   - Chief Complaint, HPI, PMH, Examination Findings
   - Primary Diagnosis
   - **3-5 Differential Diagnoses** with confidence scores, reasoning, ICD codes
   - **Severity Assessment** (mild/moderate/severe/emergency) with reasoning
   - **Red Flag Alerts** with urgency levels (immediate/urgent/monitor)
   - Prescription with medications, dosage, frequency, duration
   - Follow-up recommendations
5. **Review**: View clinical record with selectable differential diagnoses, severity banner, and red flag alerts

### AI Disease Prediction
- POST /api/ai/predict-disease - Standalone disease prediction from symptoms
- Returns 3-5 differential diagnoses with confidence percentages
- Severity assessment with reasoning
- Red flag alerts with urgency and recommended actions
- Recommended diagnostic tests

### Smart Prescription Tools
- POST /api/ai/smart-prescription - Comprehensive prescription safety analysis
- **Drug Interaction Checking**: Detects interactions between all prescribed medications with severity levels
- **Allergy Detection**: Cross-references medications against patient's known allergies (e.g., catches Penicillin allergy vs Amoxicillin)
- **AI Dose Recommendations**: Based on patient age, weight, and medical history
- **Generic Medicine Alternatives**: Suggests cost-effective generic equivalents with estimated savings
- Overall safety score (0-100)

### Digital Prescriptions
- Auto-generated from clinical records
- Includes doctor/patient info, medications, instructions, diagnosis
- Stored in database for future reference

### Settings
- User profile display
- Language preference management
- Supported languages grid (12 Indian languages)
- Logout functionality
- App version and security info

## Supported Languages
English, Hindi, Tamil, Telugu, Kannada, Malayalam, Bengali, Marathi, Gujarati, Punjabi, Odia + Auto-detect

## API Endpoints
| Method | Path | Description |
|--------|------|-------------|
| POST | /api/auth/register | Register doctor account |
| POST | /api/auth/login | Login with credentials |
| GET | /api/auth/session | Google OAuth session exchange |
| GET | /api/auth/me | Get current user |
| POST | /api/auth/logout | Logout |
| POST | /api/patients | Create patient |
| GET | /api/patients | List patients |
| GET | /api/patients/:id | Get patient details |
| PUT | /api/patients/:id | Update patient |
| POST | /api/consultations | Create consultation |
| GET | /api/consultations | List consultations |
| GET | /api/consultations/:id | Get consultation |
| PUT | /api/consultations/:id | Update consultation |
| POST | /api/ai/transcribe | Transcribe audio |
| POST | /api/ai/generate-clinical-record | Generate clinical record from transcript |
| POST | /api/ai/generate-prescription | Generate prescription |
| GET | /api/prescriptions | List prescriptions |
| GET | /api/prescriptions/:id | Get prescription |
| GET | /api/dashboard/stats | Dashboard statistics |

## Design System
- **Theme**: Medical Trust Light Theme
- **Primary Color**: Deep Sky Blue (#0284c7)
- **Background**: Slate 50 (#f8fafc)
- **Typography**: System fonts, weights 400-700
- **Spacing**: 8pt grid (4, 8, 12, 16, 24, 32, 48)
- **Icons**: Ionicons from @expo/vector-icons

## Data Security
- JWT tokens with 7-day expiry
- Patient consent required before recording
- Session-based authentication
- MongoDB with excluded _id fields in API responses

## Known Issues
- ngrok tunnel connectivity can be flaky (infrastructure, not code issue)
- Google OAuth shows alert on mobile (full web browser integration planned)

## Future Enhancements
- Real-time translation between languages
- PDF prescription export/download
- Appointment scheduling integration
- Telemedicine video consultation
- Health record API integration (ABDM/FHIR)
- **Revenue opportunity**: Premium subscription for AI-powered analytics, multi-clinic management, and automated health record integration
