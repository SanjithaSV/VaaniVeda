from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session, joinedload

from app.api.serializers import serialize_consultation_detail, serialize_consultation_summary
from app.database import get_db
from app.models.clinical import (
    AudioMetadata,
    Consultation,
    Doctor,
    Patient,
    SOAPNote,
    SOAPStatement,
    Transcript,
    TranscriptSegment,
)
from app.schemas.clinical import (
    ApproveConsultationRequest,
    AudioMetadataOut,
    ConsultationCreate,
    ConsultationDetailOut,
    ConsultationSummaryOut,
    PatientSummaryOut,
    PatientSummaryRequest,
    SOAPStatementCreate,
    SOAPStatementOut,
    SOAPStatementUpdate,
    TranscriptUpdateRequest,
)
from app.services.audio_service import delete_audio_file, get_audio_file_path, save_uploaded_audio
from app.services.fhir_exporter import export_consultation_to_fhir
from app.services.patient_summary import build_patient_summary
from app.services.pipeline_service import reverify_statement, run_clinical_pipeline
from app.services.stt_service import STTTranscriptionError, STTUnavailableError, transcribe_audio

router = APIRouter(prefix="/api/consultations", tags=["consultations"])


def _load_consultation(db: Session, consultation_id: str) -> Consultation:
    c = (
        db.query(Consultation)
        .options(
            joinedload(Consultation.patient),
            joinedload(Consultation.doctor),
            joinedload(Consultation.audio),
            joinedload(Consultation.transcript).joinedload(Transcript.segments),
            joinedload(Consultation.entities),
            joinedload(Consultation.prescriptions),
            joinedload(Consultation.soap_note)
            .joinedload(SOAPNote.statements)
            .joinedload(SOAPStatement.evidence_mappings),
            joinedload(Consultation.soap_note)
            .joinedload(SOAPNote.statements)
            .joinedload(SOAPStatement.verification),
        )
        .filter(Consultation.id == consultation_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Consultation not found.")
    return c


@router.post("", response_model=ConsultationDetailOut, status_code=201)
def create_consultation(payload: ConsultationCreate, db: Session = Depends(get_db)):
    patient = Patient(
        name=payload.patient.name,
        mrn=payload.patient.mrn,
        age=payload.patient.age,
        gender=payload.patient.gender,
        preferred_language=payload.patient.preferred_language,
    )
    db.add(patient)

    doc_in = payload.doctor
    doctor = Doctor(
        name=doc_in.name if doc_in else "Dr. Ananya Sharma",
        specialty=doc_in.specialty if doc_in else "General Medicine (OPD)",
        registration_number=doc_in.registration_number if doc_in else None,
        hospital_name=doc_in.hospital_name if doc_in else "City OPD Clinic",
    )
    db.add(doctor)
    db.flush()

    consultation = Consultation(
        patient_id=patient.id,
        doctor_id=doctor.id,
        title=payload.title,
        language_mode=payload.language_mode,
        status="created",
        approval_status="unapproved",
        is_demo=False,
    )
    db.add(consultation)
    db.commit()
    return serialize_consultation_detail(_load_consultation(db, consultation.id))


@router.get("", response_model=List[ConsultationSummaryOut])
def list_consultations(
    q: Optional[str] = Query(None, description="Search by patient name, title, or doctor"),
    status: Optional[str] = Query(None),
    is_demo: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Consultation)
        .options(
            joinedload(Consultation.patient),
            joinedload(Consultation.doctor),
            joinedload(Consultation.soap_note)
            .joinedload(SOAPNote.statements)
            .joinedload(SOAPStatement.verification),
        )
        .order_by(Consultation.created_at.desc())
    )
    if status:
        query = query.filter(Consultation.status == status)
    if is_demo is not None:
        query = query.filter(Consultation.is_demo == is_demo)

    items = query.all()
    if q:
        needle = q.strip().lower()
        items = [
            c
            for c in items
            if needle in (c.title or "").lower()
            or needle in (c.patient.name.lower() if c.patient else "")
            or needle in (c.doctor.name.lower() if c.doctor else "")
            or needle in (c.language_mode or "").lower()
        ]
    return [serialize_consultation_summary(c) for c in items]


@router.get("/{consultation_id}", response_model=ConsultationDetailOut)
def get_consultation(consultation_id: str, db: Session = Depends(get_db)):
    return serialize_consultation_detail(_load_consultation(db, consultation_id))


@router.delete("/{consultation_id}", status_code=204)
def delete_consultation(consultation_id: str, db: Session = Depends(get_db)):
    c = db.query(Consultation).options(joinedload(Consultation.audio)).filter(Consultation.id == consultation_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Consultation not found.")
    if c.audio:
        delete_audio_file(c.audio.stored_filename)
    db.delete(c)
    db.commit()
    return None


@router.post("/{consultation_id}/audio", response_model=AudioMetadataOut)
async def upload_consultation_audio(
    consultation_id: str,
    file: UploadFile = File(...),
    source_type: str = Form("upload"),
    db: Session = Depends(get_db),
):
    c = db.query(Consultation).options(joinedload(Consultation.audio)).filter(Consultation.id == consultation_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Consultation not found.")

    saved = await save_uploaded_audio(file)

    if c.audio:
        delete_audio_file(c.audio.stored_filename)
        db.delete(c.audio)
        db.flush()

    audio_meta = AudioMetadata(
        consultation_id=c.id,
        stored_filename=saved["stored_filename"],
        original_filename=saved["original_filename"],
        mime_type=saved["mime_type"],
        file_size_bytes=saved["file_size_bytes"],
        duration_seconds=saved["duration_seconds"],
        source_type=source_type if source_type in ("upload", "recording") else "upload",
    )
    db.add(audio_meta)
    c.status = "audio_uploaded"
    db.commit()
    db.refresh(audio_meta)

    return AudioMetadataOut(
        id=audio_meta.id,
        original_filename=audio_meta.original_filename,
        mime_type=audio_meta.mime_type,
        file_size_bytes=audio_meta.file_size_bytes,
        duration_seconds=audio_meta.duration_seconds,
        source_type=audio_meta.source_type,
        uploaded_at=audio_meta.uploaded_at,
        stream_url=f"/api/consultations/{c.id}/audio",
    )


@router.get("/{consultation_id}/audio")
def stream_consultation_audio(consultation_id: str, db: Session = Depends(get_db)):
    audio = db.query(AudioMetadata).filter(AudioMetadata.consultation_id == consultation_id).first()
    if not audio:
        raise HTTPException(status_code=404, detail="No audio file associated with this consultation.")
    path = get_audio_file_path(audio.stored_filename)
    if not path:
        raise HTTPException(status_code=404, detail="Audio file not found in secure storage.")
    return FileResponse(path=str(path), media_type=audio.mime_type, filename=audio.original_filename)


@router.post("/{consultation_id}/transcribe", response_model=ConsultationDetailOut)
def transcribe_consultation(consultation_id: str, db: Session = Depends(get_db)):
    c = _load_consultation(db, consultation_id)
    if not c.audio:
        raise HTTPException(status_code=400, detail="Please upload or record consultation audio first.")

    path = get_audio_file_path(c.audio.stored_filename)
    if not path:
        raise HTTPException(status_code=404, detail="Audio file not found in storage.")

    try:
        result = transcribe_audio(path, language_mode=c.language_mode)
    except STTUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "STT_UNAVAILABLE",
                "message": str(exc),
                "action": "Install faster-whisper or configure OPENAI_API_KEY in backend/.env, or enter/edit the transcript manually.",
            },
        )
    except STTTranscriptionError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "STT_TRANSCRIPTION_FAILED",
                "message": str(exc),
                "action": "Retry transcription, upload a clearer audio file, or enter/edit the transcript manually.",
            },
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "code": "STT_INTERNAL_ERROR",
                "message": f"Speech-to-text transcription failed: {exc}",
            },
        )

    if c.transcript:
        db.delete(c.transcript)
        db.flush()

    transcript = Transcript(
        consultation_id=c.id,
        full_text=result.full_text,
        language_detected=result.language_detected,
        provider=result.provider,
        average_confidence=result.average_confidence,
        is_edited=False,
    )
    db.add(transcript)
    db.flush()

    for seg in result.segments:
        db.add(
            TranscriptSegment(
                transcript_id=transcript.id,
                segment_index=seg.segment_index,
                speaker=seg.speaker,
                start_time=seg.start_time,
                end_time=seg.end_time,
                text=seg.text,
                confidence=seg.confidence,
            )
        )

    c.stt_provider_used = result.provider
    c.status = "transcribed"
    db.commit()
    return serialize_consultation_detail(_load_consultation(db, c.id))


@router.put("/{consultation_id}/transcript", response_model=ConsultationDetailOut)
def update_transcript(
    consultation_id: str,
    payload: TranscriptUpdateRequest,
    db: Session = Depends(get_db),
):
    c = _load_consultation(db, consultation_id)
    if not payload.segments:
        raise HTTPException(status_code=400, detail="Transcript must contain at least one segment.")

    if c.transcript:
        db.delete(c.transcript)
        db.flush()

    full_text = " ".join(s.text.strip() for s in payload.segments if s.text.strip())
    transcript = Transcript(
        consultation_id=c.id,
        full_text=full_text,
        language_detected=c.language_mode,
        provider=c.stt_provider_used or "manual_entry",
        average_confidence=None,
        is_edited=True,
    )
    db.add(transcript)
    db.flush()

    for idx, seg in enumerate(payload.segments):
        db.add(
            TranscriptSegment(
                transcript_id=transcript.id,
                segment_index=idx,
                speaker=seg.speaker or "Unknown",
                start_time=float(seg.start_time),
                end_time=float(seg.end_time),
                text=seg.text.strip(),
                confidence=seg.confidence,
            )
        )

    c.status = "transcribed"
    db.commit()
    return serialize_consultation_detail(_load_consultation(db, c.id))


@router.post("/{consultation_id}/generate", response_model=ConsultationDetailOut)
def generate_clinical_note(consultation_id: str, db: Session = Depends(get_db)):
    c = _load_consultation(db, consultation_id)
    if not c.transcript or not c.transcript.segments:
        raise HTTPException(
            status_code=400,
            detail="A transcript is required before generating clinical extraction and SOAP notes.",
        )

    run_clinical_pipeline(db, c)
    return serialize_consultation_detail(_load_consultation(db, c.id))


@router.patch("/{consultation_id}/statements/{statement_id}", response_model=SOAPStatementOut)
def update_soap_statement(
    consultation_id: str,
    statement_id: str,
    payload: SOAPStatementUpdate,
    db: Session = Depends(get_db),
):
    c = _load_consultation(db, consultation_id)
    if not c.soap_note:
        raise HTTPException(status_code=404, detail="SOAP note not found for consultation.")

    stmt = next((s for s in c.soap_note.statements if s.id == statement_id), None)
    if not stmt:
        raise HTTPException(status_code=404, detail="SOAP statement not found.")

    text_changed = False
    if payload.text is not None and payload.text.strip() != stmt.text:
        stmt.text = payload.text.strip()
        stmt.is_missing_placeholder = False
        stmt.doctor_verified = False
        text_changed = True

    if payload.doctor_verified is not None:
        stmt.doctor_verified = payload.doctor_verified
        if payload.doctor_verified:
            stmt.needs_doctor_verification = False

    if payload.needs_doctor_verification is not None:
        stmt.needs_doctor_verification = payload.needs_doctor_verification

    if payload.is_removed is not None:
        stmt.is_removed = payload.is_removed

    # Any edit revokes prior approval until re-approved by doctor
    if c.soap_note.is_approved:
        c.soap_note.is_approved = False
        c.approval_status = "draft"
        c.status = "pending_review"

    db.commit()

    if text_changed and c.transcript:
        stmt = reverify_statement(db, stmt, c.transcript.segments)
    else:
        db.refresh(stmt)

    # Reload via consultation detail to ensure relationships are populated
    refreshed_c = _load_consultation(db, consultation_id)
    detail = serialize_consultation_detail(refreshed_c)
    out_stmt = next(s for s in detail.soap_note.statements if s.id == statement_id)
    return out_stmt


@router.post("/{consultation_id}/statements", response_model=SOAPStatementOut, status_code=201)
def add_soap_statement(
    consultation_id: str,
    payload: SOAPStatementCreate,
    db: Session = Depends(get_db),
):
    c = _load_consultation(db, consultation_id)
    if not c.soap_note or not c.transcript:
        raise HTTPException(status_code=400, detail="Generate a SOAP note first before adding statements.")

    next_order = max((s.order_index for s in c.soap_note.statements), default=-1) + 1
    stmt = SOAPStatement(
        soap_note_id=c.soap_note.id,
        section=payload.section,
        subsection=payload.subsection,
        text=payload.text.strip(),
        is_missing_placeholder=False,
        doctor_verified=False,
        needs_doctor_verification=False,
        is_removed=False,
        order_index=next_order,
    )
    db.add(stmt)
    c.soap_note.is_approved = False
    c.approval_status = "draft"
    c.status = "pending_review"
    db.commit()
    db.refresh(stmt)

    reverify_statement(db, stmt, c.transcript.segments)

    refreshed_c = _load_consultation(db, consultation_id)
    detail = serialize_consultation_detail(refreshed_c)
    return next(s for s in detail.soap_note.statements if s.id == stmt.id)


@router.post("/{consultation_id}/approve", response_model=ConsultationDetailOut)
def approve_consultation(
    consultation_id: str,
    payload: ApproveConsultationRequest,
    db: Session = Depends(get_db),
):
    c = _load_consultation(db, consultation_id)
    if not c.soap_note:
        raise HTTPException(status_code=400, detail="No SOAP note available to approve.")

    unresolved = [
        st
        for st in c.soap_note.statements
        if not st.is_removed
        and not st.is_missing_placeholder
        and st.verification
        and st.verification.status in ("UNSUPPORTED", "CONTRADICTED")
        and not st.doctor_verified
    ]
    if unresolved and not payload.acknowledge_flagged:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "UNVERIFIED_FLAGGED_STATEMENTS",
                "message": (
                    f"{len(unresolved)} unsupported or contradicted statement(s) have not been verified or removed. "
                    "Resolve, remove, or verify them before approving the clinical note."
                ),
                "unresolved_count": len(unresolved),
            },
        )

    now = datetime.now(timezone.utc)
    c.soap_note.is_approved = True
    c.soap_note.approved_at = now
    c.soap_note.approved_by = payload.doctor_name.strip()
    c.approval_status = "approved"
    c.status = "approved"
    c.approved_at = now
    c.approved_by = payload.doctor_name.strip()
    db.commit()
    return serialize_consultation_detail(_load_consultation(db, c.id))


@router.post("/{consultation_id}/patient-summary", response_model=PatientSummaryOut)
def get_patient_summary(
    consultation_id: str,
    payload: PatientSummaryRequest,
    db: Session = Depends(get_db),
):
    c = _load_consultation(db, consultation_id)
    if not c.soap_note:
        raise HTTPException(status_code=400, detail="Generate a SOAP note before creating a patient summary.")
    return build_patient_summary(c, language=payload.language)


@router.get("/{consultation_id}/fhir")
def export_fhir_record(
    consultation_id: str,
    download: bool = Query(False),
    db: Session = Depends(get_db),
):
    c = _load_consultation(db, consultation_id)
    bundle = export_consultation_to_fhir(c)
    headers = {}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="vaaniveda-fhir-{consultation_id[:8]}.json"'
    return JSONResponse(content=bundle, headers=headers)
