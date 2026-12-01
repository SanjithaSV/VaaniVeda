import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routes_consultations import _load_consultation
from app.api.serializers import serialize_consultation_detail
from app.config import settings
from app.data.synthetic_dataset import (
    SYNTHETIC_CONSULTATIONS,
    generate_synthetic_demo_wav,
    get_scenario_by_key,
)
from app.database import get_db
from app.models.clinical import (
    AudioMetadata,
    Consultation,
    Doctor,
    Patient,
    Transcript,
    TranscriptSegment,
)
from app.schemas.clinical import ConsultationDetailOut
from app.services.pipeline_service import run_clinical_pipeline

router = APIRouter(prefix="/api/demo", tags=["demo"])


@router.get("/scenarios")
def list_demo_scenarios() -> List[Dict[str, Any]]:
    return [
        {
            "key": sc["key"],
            "title": sc["title"],
            "language_mode": sc["language_mode"],
            "patient_name": sc["patient"]["name"],
            "segment_count": len(sc["segments"]),
            "has_audit_challenges": bool(sc.get("demo_audit_challenges")),
        }
        for sc in SYNTHETIC_CONSULTATIONS
    ]


@router.post("/scenarios/{scenario_key}/create", response_model=ConsultationDetailOut, status_code=201)
def create_demo_consultation(
    scenario_key: str,
    include_audit_challenges: bool = Query(
        True,
        description="Include synthetic unsupported/contradicted audit statements to demonstrate verification flagging.",
    ),
    db: Session = Depends(get_db),
):
    scenario = get_scenario_by_key(scenario_key)
    if not scenario:
        raise HTTPException(status_code=404, detail=f"Demo scenario '{scenario_key}' not found.")

    pat_data = scenario["patient"]
    doc_data = scenario["doctor"]

    patient = Patient(
        name=pat_data["name"],
        mrn=pat_data.get("mrn"),
        age=pat_data.get("age"),
        gender=pat_data.get("gender"),
        preferred_language=pat_data.get("preferred_language", "hindi"),
    )
    doctor = Doctor(
        name=doc_data["name"],
        specialty=doc_data.get("specialty"),
        registration_number=doc_data.get("registration_number"),
        hospital_name=doc_data.get("hospital_name"),
    )
    db.add(patient)
    db.add(doctor)
    db.flush()

    consultation = Consultation(
        patient_id=patient.id,
        doctor_id=doctor.id,
        title=scenario["title"],
        language_mode=scenario["language_mode"],
        status="transcribed",
        approval_status="draft",
        is_demo=True,
        demo_scenario_key=scenario["key"],
        stt_provider_used="demo_synthetic_transcript",
    )
    db.add(consultation)
    db.flush()

    # Create synthetic WAV placeholder so audio playback works cleanly in demo mode
    stored_name = f"demo_{uuid.uuid4().hex}.wav"
    audio_path = settings.audio_dir_path / stored_name
    max_end = max((s["end_time"] for s in scenario["segments"]), default=8.0)
    duration = generate_synthetic_demo_wav(audio_path, duration_seconds=min(max_end, 12.0))
    db.add(
        AudioMetadata(
            consultation_id=consultation.id,
            stored_filename=stored_name,
            original_filename=f"{scenario['key']}_demo_audio.wav",
            mime_type="audio/wav",
            file_size_bytes=audio_path.stat().st_size,
            duration_seconds=duration,
            source_type="demo",
        )
    )

    full_text = " ".join(s["text"] for s in scenario["segments"])
    confs = [s["confidence"] for s in scenario["segments"] if s.get("confidence") is not None]
    transcript = Transcript(
        consultation_id=consultation.id,
        full_text=full_text,
        language_detected=scenario["language_mode"],
        provider="demo_synthetic_transcript",
        average_confidence=round(sum(confs) / len(confs), 3) if confs else None,
        is_edited=False,
    )
    db.add(transcript)
    db.flush()

    for idx, seg in enumerate(scenario["segments"]):
        db.add(
            TranscriptSegment(
                transcript_id=transcript.id,
                segment_index=idx,
                speaker=seg["speaker"],
                start_time=seg["start_time"],
                end_time=seg["end_time"],
                text=seg["text"],
                confidence=seg.get("confidence"),
            )
        )
    db.commit()

    loaded = _load_consultation(db, consultation.id)
    challenges = scenario.get("demo_audit_challenges") if include_audit_challenges else None
    run_clinical_pipeline(db, loaded, extra_audit_statements=challenges)

    return serialize_consultation_detail(_load_consultation(db, consultation.id))
