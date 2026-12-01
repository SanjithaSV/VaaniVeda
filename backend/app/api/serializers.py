import json
from typing import List

from app.models.clinical import Consultation
from app.schemas.clinical import (
    AudioMetadataOut,
    ConsultationDetailOut,
    ConsultationSummaryOut,
    DoctorOut,
    EvidenceMappingOut,
    ExtractedEntityOut,
    PatientOut,
    PrescriptionOut,
    SOAPNoteOut,
    SOAPStatementOut,
    TranscriptOut,
    TranscriptSegmentOut,
    VerificationResultOut,
)


def serialize_consultation_summary(c: Consultation) -> ConsultationSummaryOut:
    supported = 0
    flagged = 0
    total = 0
    if c.soap_note:
        for st in c.soap_note.statements:
            if st.is_removed or st.is_missing_placeholder:
                continue
            total += 1
            status = st.verification.status if st.verification else "SUPPORTED"
            if status == "SUPPORTED":
                supported += 1
            else:
                flagged += 1

    return ConsultationSummaryOut(
        id=c.id,
        title=c.title,
        language_mode=c.language_mode,
        status=c.status,
        approval_status=c.approval_status,
        is_demo=bool(c.is_demo),
        demo_scenario_key=c.demo_scenario_key,
        patient_name=c.patient.name if c.patient else "Unnamed Patient",
        doctor_name=c.doctor.name if c.doctor else "Unassigned Doctor",
        encounter_date=c.encounter_date,
        created_at=c.created_at,
        supported_count=supported,
        flagged_count=flagged,
        total_statements=total,
    )


def serialize_consultation_detail(c: Consultation) -> ConsultationDetailOut:
    audio_out = None
    if c.audio:
        audio_out = AudioMetadataOut(
            id=c.audio.id,
            original_filename=c.audio.original_filename,
            mime_type=c.audio.mime_type,
            file_size_bytes=c.audio.file_size_bytes,
            duration_seconds=c.audio.duration_seconds,
            source_type=c.audio.source_type,
            uploaded_at=c.audio.uploaded_at,
            stream_url=f"/api/consultations/{c.id}/audio",
        )

    transcript_out = None
    if c.transcript:
        transcript_out = TranscriptOut(
            id=c.transcript.id,
            full_text=c.transcript.full_text,
            language_detected=c.transcript.language_detected,
            provider=c.transcript.provider,
            average_confidence=c.transcript.average_confidence,
            is_edited=bool(c.transcript.is_edited),
            segments=[TranscriptSegmentOut.model_validate(s) for s in c.transcript.segments],
        )

    soap_out = None
    if c.soap_note:
        try:
            missing_sections: List[str] = json.loads(c.soap_note.missing_sections_json or "[]")
        except Exception:
            missing_sections = []
        stmts_out = []
        for st in c.soap_note.statements:
            stmts_out.append(
                SOAPStatementOut(
                    id=st.id,
                    section=st.section,
                    subsection=st.subsection,
                    text=st.text,
                    is_missing_placeholder=bool(st.is_missing_placeholder),
                    doctor_verified=bool(st.doctor_verified),
                    needs_doctor_verification=bool(st.needs_doctor_verification),
                    is_removed=bool(st.is_removed),
                    order_index=st.order_index,
                    evidence_mappings=[EvidenceMappingOut.model_validate(e) for e in st.evidence_mappings],
                    verification=VerificationResultOut.model_validate(st.verification) if st.verification else None,
                )
            )
        soap_out = SOAPNoteOut(
            id=c.soap_note.id,
            version=c.soap_note.version,
            generation_provider=c.soap_note.generation_provider,
            missing_sections=missing_sections,
            is_approved=bool(c.soap_note.is_approved),
            approved_at=c.soap_note.approved_at,
            approved_by=c.soap_note.approved_by,
            statements=stmts_out,
        )

    return ConsultationDetailOut(
        id=c.id,
        title=c.title,
        language_mode=c.language_mode,
        status=c.status,
        approval_status=c.approval_status,
        is_demo=bool(c.is_demo),
        demo_scenario_key=c.demo_scenario_key,
        stt_provider_used=c.stt_provider_used,
        llm_provider_used=c.llm_provider_used,
        approved_at=c.approved_at,
        approved_by=c.approved_by,
        encounter_date=c.encounter_date,
        created_at=c.created_at,
        updated_at=c.updated_at,
        patient=PatientOut.model_validate(c.patient) if c.patient else None,
        doctor=DoctorOut.model_validate(c.doctor) if c.doctor else None,
        audio=audio_out,
        transcript=transcript_out,
        entities=[ExtractedEntityOut.model_validate(e) for e in c.entities],
        soap_note=soap_out,
        prescriptions=[PrescriptionOut.model_validate(p) for p in c.prescriptions],
    )
