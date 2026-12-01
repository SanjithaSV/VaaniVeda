from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


VerificationStatus = Literal[
    "SUPPORTED", "PARTIALLY_SUPPORTED", "UNSUPPORTED", "CONTRADICTED"
]
EvidenceStatus = Literal[
    "explicitly_stated", "unconfirmed_interpretation", "not_mentioned", "contradictory"
]
SOAPSection = Literal["S", "O", "A", "P"]
LanguageMode = Literal["hinglish", "tamil_english", "english"]


class PatientInput(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    mrn: Optional[str] = Field(None, max_length=64)
    age: Optional[int] = Field(None, ge=0, le=130)
    gender: Optional[str] = Field(None, max_length=32)
    preferred_language: str = Field("hinglish", max_length=32)


class PatientOut(PatientInput):
    model_config = ConfigDict(from_attributes=True)
    id: str


class DoctorInput(BaseModel):
    name: str = Field("Dr. Ananya Sharma", min_length=1, max_length=120)
    specialty: Optional[str] = Field("General Medicine (OPD)", max_length=120)
    registration_number: Optional[str] = Field(None, max_length=64)
    hospital_name: Optional[str] = Field("City OPD Clinic", max_length=160)


class DoctorOut(DoctorInput):
    model_config = ConfigDict(from_attributes=True)
    id: str


class ConsultationCreate(BaseModel):
    title: str = Field("OPD Consultation", min_length=1, max_length=200)
    language_mode: LanguageMode = "hinglish"
    patient: PatientInput
    doctor: Optional[DoctorInput] = None


class AudioMetadataOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    duration_seconds: Optional[float] = None
    source_type: str
    uploaded_at: datetime
    stream_url: str = ""


class TranscriptSegmentIn(BaseModel):
    segment_index: int
    speaker: str = "Unknown"
    start_time: float = 0.0
    end_time: float = 0.0
    text: str
    confidence: Optional[float] = None


class TranscriptSegmentOut(TranscriptSegmentIn):
    model_config = ConfigDict(from_attributes=True)
    id: str


class TranscriptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    full_text: str
    language_detected: Optional[str] = None
    provider: str
    average_confidence: Optional[float] = None
    is_edited: bool
    segments: List[TranscriptSegmentOut] = []


class TranscriptUpdateRequest(BaseModel):
    segments: List[TranscriptSegmentIn]


class ExtractedEntityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    category: str
    extracted_value: str
    original_text: Optional[str] = None
    segment_id: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    speaker: Optional[str] = None
    evidence_status: str
    confidence: Optional[float] = None


class EvidenceMappingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    segment_id: str
    matched_quote: str
    start_time: float
    end_time: float
    speaker: Optional[str] = None
    match_score: float
    match_method: str


class VerificationResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    status: VerificationStatus
    confidence: float
    rationale: str
    conflicting_quote: Optional[str] = None


class SOAPStatementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    section: SOAPSection
    subsection: str
    text: str
    is_missing_placeholder: bool
    doctor_verified: bool
    needs_doctor_verification: bool
    is_removed: bool
    order_index: int
    evidence_mappings: List[EvidenceMappingOut] = []
    verification: Optional[VerificationResultOut] = None


class SOAPNoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version: int
    generation_provider: str
    missing_sections: List[str] = []
    is_approved: bool
    approved_at: Optional[datetime] = None
    approved_by: Optional[str] = None
    statements: List[SOAPStatementOut] = []


class SOAPStatementUpdate(BaseModel):
    text: Optional[str] = None
    doctor_verified: Optional[bool] = None
    needs_doctor_verification: Optional[bool] = None
    is_removed: Optional[bool] = None


class SOAPStatementCreate(BaseModel):
    section: SOAPSection
    subsection: str = "Clinical Note"
    text: str = Field(..., min_length=1)


class PrescriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    medication_name: str
    dosage: Optional[str] = None
    route: Optional[str] = None
    frequency: Optional[str] = None
    duration: Optional[str] = None
    instructions: Optional[str] = None
    segment_id: Optional[str] = None
    verification_status: str


class ConsultationSummaryOut(BaseModel):
    id: str
    title: str
    language_mode: str
    status: str
    approval_status: str
    is_demo: bool
    demo_scenario_key: Optional[str] = None
    patient_name: str
    doctor_name: str
    encounter_date: datetime
    created_at: datetime
    supported_count: int = 0
    flagged_count: int = 0
    total_statements: int = 0


class ConsultationDetailOut(BaseModel):
    id: str
    title: str
    language_mode: str
    status: str
    approval_status: str
    is_demo: bool
    demo_scenario_key: Optional[str] = None
    stt_provider_used: Optional[str] = None
    llm_provider_used: Optional[str] = None
    approved_at: Optional[datetime] = None
    approved_by: Optional[str] = None
    encounter_date: datetime
    created_at: datetime
    updated_at: datetime
    patient: Optional[PatientOut] = None
    doctor: Optional[DoctorOut] = None
    audio: Optional[AudioMetadataOut] = None
    transcript: Optional[TranscriptOut] = None
    entities: List[ExtractedEntityOut] = []
    soap_note: Optional[SOAPNoteOut] = None
    prescriptions: List[PrescriptionOut] = []


class ApproveConsultationRequest(BaseModel):
    doctor_name: str = Field(..., min_length=1, max_length=120)
    acknowledge_flagged: bool = False


class PatientSummaryRequest(BaseModel):
    language: Literal["hindi", "english", "tamil_english"] = "hindi"


class PatientSummaryOut(BaseModel):
    consultation_id: str
    language: str
    is_approved_note: bool
    disclaimer: str
    title: str
    what_doctor_recorded: List[str]
    medicines_prescribed: List[Dict[str, str]]
    tests_recommended: List[str]
    follow_up_instructions: List[str]
    advice: List[str]
    plain_text: str


class DashboardStatsOut(BaseModel):
    total_consultations: int
    real_consultations: int
    demo_consultations: int
    processed_consultations: int
    pending_reviews: int
    approved_consultations: int
    verification_breakdown: Dict[str, int]
    recent_consultations: List[ConsultationSummaryOut]


class SystemStatusOut(BaseModel):
    app_name: str
    stt_configured_provider: str
    stt_active_provider: str
    stt_available: bool
    stt_setup_message: Optional[str] = None
    llm_configured_provider: str
    llm_active_provider: str
    llm_config_valid: bool = True
    llm_external_configured: bool
    llm_providers_available: Dict[str, bool] = {}
    llm_setup_message: Optional[str] = None
    database_connected: bool
    supported_audio_formats: List[str]
    max_audio_size_mb: int
    supported_languages: List[str]
    safety_disclaimer: str
