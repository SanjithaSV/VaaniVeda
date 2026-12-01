import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Doctor(Base):
    __tablename__ = "doctors"

    id = Column(String(36), primary_key=True, default=_uuid)
    name = Column(String(120), nullable=False)
    specialty = Column(String(120), nullable=True, default="General Medicine (OPD)")
    registration_number = Column(String(64), nullable=True)
    hospital_name = Column(String(160), nullable=True, default="City OPD Clinic")
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    consultations = relationship("Consultation", back_populates="doctor")


class Patient(Base):
    __tablename__ = "patients"

    id = Column(String(36), primary_key=True, default=_uuid)
    mrn = Column(String(64), nullable=True, index=True)
    name = Column(String(120), nullable=False)
    age = Column(Integer, nullable=True)
    gender = Column(String(32), nullable=True)
    preferred_language = Column(String(32), nullable=False, default="hinglish")
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    consultations = relationship("Consultation", back_populates="patient")


class Consultation(Base):
    __tablename__ = "consultations"

    id = Column(String(36), primary_key=True, default=_uuid)
    patient_id = Column(String(36), ForeignKey("patients.id", ondelete="SET NULL"), nullable=True)
    doctor_id = Column(String(36), ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(200), nullable=False, default="OPD Consultation")
    language_mode = Column(String(32), nullable=False, default="hinglish")
    status = Column(String(32), nullable=False, default="created")
    # created | audio_uploaded | transcribed | pending_review | approved
    is_demo = Column(Boolean, nullable=False, default=False)
    demo_scenario_key = Column(String(64), nullable=True)
    stt_provider_used = Column(String(64), nullable=True)
    llm_provider_used = Column(String(64), nullable=True)
    approval_status = Column(String(32), nullable=False, default="unapproved")
    # unapproved | draft | approved
    approved_at = Column(DateTime(timezone=True), nullable=True)
    approved_by = Column(String(120), nullable=True)
    encounter_date = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    patient = relationship("Patient", back_populates="consultations")
    doctor = relationship("Doctor", back_populates="consultations")
    audio = relationship(
        "AudioMetadata",
        back_populates="consultation",
        uselist=False,
        cascade="all, delete-orphan",
    )
    transcript = relationship(
        "Transcript",
        back_populates="consultation",
        uselist=False,
        cascade="all, delete-orphan",
    )
    entities = relationship(
        "ExtractedEntity",
        back_populates="consultation",
        cascade="all, delete-orphan",
    )
    soap_note = relationship(
        "SOAPNote",
        back_populates="consultation",
        uselist=False,
        cascade="all, delete-orphan",
    )
    prescriptions = relationship(
        "Prescription",
        back_populates="consultation",
        cascade="all, delete-orphan",
    )


class AudioMetadata(Base):
    __tablename__ = "audio_metadata"

    id = Column(String(36), primary_key=True, default=_uuid)
    consultation_id = Column(
        String(36), ForeignKey("consultations.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    stored_filename = Column(String(255), nullable=False)  # Private UUID name, never exposed as FS path
    original_filename = Column(String(255), nullable=False)
    mime_type = Column(String(100), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    duration_seconds = Column(Float, nullable=True)
    source_type = Column(String(32), nullable=False, default="upload")  # upload | recording | demo
    uploaded_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    consultation = relationship("Consultation", back_populates="audio")


class Transcript(Base):
    __tablename__ = "transcripts"

    id = Column(String(36), primary_key=True, default=_uuid)
    consultation_id = Column(
        String(36), ForeignKey("consultations.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    full_text = Column(Text, nullable=False, default="")
    language_detected = Column(String(32), nullable=True)
    provider = Column(String(64), nullable=False, default="manual")
    average_confidence = Column(Float, nullable=True)
    is_edited = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    consultation = relationship("Consultation", back_populates="transcript")
    segments = relationship(
        "TranscriptSegment",
        back_populates="transcript",
        order_by="TranscriptSegment.segment_index",
        cascade="all, delete-orphan",
    )


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id = Column(String(36), primary_key=True, default=_uuid)
    transcript_id = Column(
        String(36), ForeignKey("transcripts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    segment_index = Column(Integer, nullable=False)
    speaker = Column(String(64), nullable=False, default="Unknown")  # Doctor | Patient | Unknown
    start_time = Column(Float, nullable=False, default=0.0)
    end_time = Column(Float, nullable=False, default=0.0)
    text = Column(Text, nullable=False)
    confidence = Column(Float, nullable=True)

    transcript = relationship("Transcript", back_populates="segments")
    evidence_mappings = relationship(
        "EvidenceMapping", back_populates="segment", cascade="all, delete-orphan"
    )


class ExtractedEntity(Base):
    __tablename__ = "extracted_entities"

    id = Column(String(36), primary_key=True, default=_uuid)
    consultation_id = Column(
        String(36), ForeignKey("consultations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category = Column(String(64), nullable=False)
    # chief_complaint | hpi | past_medical_history | medication_history | allergy_history |
    # family_history | examination_finding | vital | diagnosis | treatment_plan | prescription | follow_up
    extracted_value = Column(Text, nullable=False)
    original_text = Column(Text, nullable=True)
    segment_id = Column(String(36), ForeignKey("transcript_segments.id", ondelete="SET NULL"), nullable=True)
    start_time = Column(Float, nullable=True)
    end_time = Column(Float, nullable=True)
    speaker = Column(String(64), nullable=True)
    evidence_status = Column(String(32), nullable=False, default="explicitly_stated")
    # explicitly_stated | unconfirmed_interpretation | not_mentioned | contradictory
    confidence = Column(Float, nullable=True)

    consultation = relationship("Consultation", back_populates="entities")


class SOAPNote(Base):
    __tablename__ = "soap_notes"

    id = Column(String(36), primary_key=True, default=_uuid)
    consultation_id = Column(
        String(36), ForeignKey("consultations.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    version = Column(Integer, nullable=False, default=1)
    generation_provider = Column(String(64), nullable=False, default="local_nlp")
    missing_sections_json = Column(Text, nullable=False, default="[]")
    is_approved = Column(Boolean, nullable=False, default=False)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    approved_by = Column(String(120), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    consultation = relationship("Consultation", back_populates="soap_note")
    statements = relationship(
        "SOAPStatement",
        back_populates="soap_note",
        order_by="SOAPStatement.order_index",
        cascade="all, delete-orphan",
    )


class SOAPStatement(Base):
    __tablename__ = "soap_statements"

    id = Column(String(36), primary_key=True, default=_uuid)
    soap_note_id = Column(
        String(36), ForeignKey("soap_notes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    section = Column(String(4), nullable=False)  # S | O | A | P
    subsection = Column(String(64), nullable=False)
    text = Column(Text, nullable=False)
    is_missing_placeholder = Column(Boolean, nullable=False, default=False)
    doctor_verified = Column(Boolean, nullable=False, default=False)
    needs_doctor_verification = Column(Boolean, nullable=False, default=False)
    is_removed = Column(Boolean, nullable=False, default=False)
    order_index = Column(Integer, nullable=False, default=0)

    soap_note = relationship("SOAPNote", back_populates="statements")
    evidence_mappings = relationship(
        "EvidenceMapping", back_populates="statement", cascade="all, delete-orphan"
    )
    verification = relationship(
        "VerificationResult",
        back_populates="statement",
        uselist=False,
        cascade="all, delete-orphan",
    )


class EvidenceMapping(Base):
    __tablename__ = "evidence_mappings"

    id = Column(String(36), primary_key=True, default=_uuid)
    statement_id = Column(
        String(36), ForeignKey("soap_statements.id", ondelete="CASCADE"), nullable=False, index=True
    )
    segment_id = Column(
        String(36), ForeignKey("transcript_segments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    matched_quote = Column(Text, nullable=False)
    start_time = Column(Float, nullable=False, default=0.0)
    end_time = Column(Float, nullable=False, default=0.0)
    speaker = Column(String(64), nullable=True)
    match_score = Column(Float, nullable=False, default=0.0)
    match_method = Column(String(64), nullable=False, default="lexicon_overlap")

    statement = relationship("SOAPStatement", back_populates="evidence_mappings")
    segment = relationship("TranscriptSegment", back_populates="evidence_mappings")


class VerificationResult(Base):
    __tablename__ = "verification_results"

    id = Column(String(36), primary_key=True, default=_uuid)
    statement_id = Column(
        String(36), ForeignKey("soap_statements.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    status = Column(String(32), nullable=False)
    # SUPPORTED | PARTIALLY_SUPPORTED | UNSUPPORTED | CONTRADICTED
    confidence = Column(Float, nullable=False, default=0.0)
    rationale = Column(Text, nullable=False)
    conflicting_quote = Column(Text, nullable=True)

    statement = relationship("SOAPStatement", back_populates="verification")


class Prescription(Base):
    __tablename__ = "prescriptions"

    id = Column(String(36), primary_key=True, default=_uuid)
    consultation_id = Column(
        String(36), ForeignKey("consultations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    medication_name = Column(String(200), nullable=False)
    dosage = Column(String(100), nullable=True)
    route = Column(String(64), nullable=True)
    frequency = Column(String(100), nullable=True)
    duration = Column(String(100), nullable=True)
    instructions = Column(Text, nullable=True)
    segment_id = Column(String(36), ForeignKey("transcript_segments.id", ondelete="SET NULL"), nullable=True)
    verification_status = Column(String(32), nullable=False, default="SUPPORTED")

    consultation = relationship("Consultation", back_populates="prescriptions")
