import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.clinical import (
    Consultation,
    EvidenceMapping,
    ExtractedEntity,
    Prescription,
    SOAPNote,
    SOAPStatement,
    TranscriptSegment,
    VerificationResult,
)
from app.services.clinical_extractor import extract_clinical_information
from app.services.evidence_engine import link_statement_to_transcript
from app.services.soap_generator import generate_soap_note
from app.services.verifier import verify_statement


def run_clinical_pipeline(
    db: Session,
    consultation: Consultation,
    extra_audit_statements: Optional[List[Dict[str, str]]] = None,
) -> SOAPNote:
    """
    Executes the full clinical documentation pipeline on a consultation's current transcript:
    1. Structured 12-category Clinical Information Extraction
    2. Evidence-grounded SOAP Note Generation
    3. Independent Evidence Linking Engine (per statement -> transcript segments)
    4. Independent Unsupported / Contradicted Finding Verification
    5. Persists entities, prescriptions, SOAP note, statements, evidence mappings, and verifications.
    """
    transcript = consultation.transcript
    if not transcript or not transcript.segments:
        raise ValueError("Cannot generate clinical note without transcript segments.")

    seg_dicts: List[Dict[str, Any]] = [
        {
            "id": seg.id,
            "segment_index": seg.segment_index,
            "speaker": seg.speaker,
            "start_time": seg.start_time,
            "end_time": seg.end_time,
            "text": seg.text,
            "confidence": seg.confidence,
        }
        for seg in transcript.segments
    ]

    # Step 1: Extract clinical entities & prescriptions
    extraction = extract_clinical_information(seg_dicts, language_mode=consultation.language_mode)

    # Clear previous extracted entities & prescriptions for regeneration
    db.query(ExtractedEntity).filter(ExtractedEntity.consultation_id == consultation.id).delete()
    db.query(Prescription).filter(Prescription.consultation_id == consultation.id).delete()

    for ent in extraction.entities:
        db.add(
            ExtractedEntity(
                consultation_id=consultation.id,
                category=ent.category,
                extracted_value=ent.extracted_value,
                original_text=ent.original_text,
                segment_id=ent.segment_id,
                start_time=ent.start_time,
                end_time=ent.end_time,
                speaker=ent.speaker,
                evidence_status=ent.evidence_status,
                confidence=ent.confidence,
            )
        )

    for rx in extraction.prescriptions:
        # Independently verify each prescription against transcript
        rx_text = " ".join(p for p in [rx.medication_name, rx.dosage or "", rx.frequency or ""] if p)
        rx_ev = link_statement_to_transcript(rx_text, seg_dicts)
        rx_ver = verify_statement(rx_text, seg_dicts, evidence=rx_ev)
        db.add(
            Prescription(
                consultation_id=consultation.id,
                medication_name=rx.medication_name,
                dosage=rx.dosage,
                route=rx.route,
                frequency=rx.frequency,
                duration=rx.duration,
                instructions=rx.instructions,
                segment_id=rx_ev[0].segment_id if rx_ev else rx.segment_id,
                verification_status=rx_ver.status,
            )
        )

    # Step 2: Generate SOAP Note
    draft_soap = generate_soap_note(extraction)

    # Increment version if regenerating
    next_version = 1
    if consultation.soap_note is not None:
        next_version = consultation.soap_note.version + 1
        db.delete(consultation.soap_note)
        db.flush()

    soap_note = SOAPNote(
        consultation_id=consultation.id,
        version=next_version,
        generation_provider=draft_soap.generation_provider,
        missing_sections_json=json.dumps(draft_soap.missing_sections),
        is_approved=False,
        approved_at=None,
        approved_by=None,
    )
    db.add(soap_note)
    db.flush()

    all_draft_statements = list(draft_soap.statements)
    if extra_audit_statements:
        from app.services.soap_generator import DraftSOAPStatement

        for item in extra_audit_statements:
            all_draft_statements.append(
                DraftSOAPStatement(
                    section=item["section"],
                    subsection=item["subsection"],
                    text=item["text"],
                    is_missing_placeholder=False,
                )
            )

    # Steps 3 & 4: Independent Evidence Linking + Verification per statement
    for idx, dst in enumerate(all_draft_statements):
        stmt = SOAPStatement(
            soap_note_id=soap_note.id,
            section=dst.section,
            subsection=dst.subsection,
            text=dst.text,
            is_missing_placeholder=dst.is_missing_placeholder,
            doctor_verified=False,
            needs_doctor_verification=False,
            is_removed=False,
            order_index=idx,
        )
        db.add(stmt)
        db.flush()

        _attach_evidence_and_verification(db, stmt, seg_dicts)

    consultation.llm_provider_used = draft_soap.generation_provider
    consultation.status = "pending_review"
    consultation.approval_status = "draft"
    consultation.approved_at = None
    consultation.approved_by = None

    db.commit()
    db.refresh(soap_note)
    return soap_note


def reverify_statement(db: Session, statement: SOAPStatement, segments: List[TranscriptSegment]) -> SOAPStatement:
    """Re-runs independent evidence linking & verification after a doctor edits or adds a statement."""
    seg_dicts = [
        {
            "id": seg.id,
            "segment_index": seg.segment_index,
            "speaker": seg.speaker,
            "start_time": seg.start_time,
            "end_time": seg.end_time,
            "text": seg.text,
            "confidence": seg.confidence,
        }
        for seg in segments
    ]
    db.query(EvidenceMapping).filter(EvidenceMapping.statement_id == statement.id).delete()
    db.query(VerificationResult).filter(VerificationResult.statement_id == statement.id).delete()
    db.flush()

    _attach_evidence_and_verification(db, statement, seg_dicts)
    db.commit()
    db.refresh(statement)
    return statement


def _attach_evidence_and_verification(
    db: Session, stmt: SOAPStatement, seg_dicts: List[Dict[str, Any]]
) -> None:
    evidence_matches = link_statement_to_transcript(
        stmt.text,
        seg_dicts,
        is_missing_placeholder=stmt.is_missing_placeholder,
    )
    for ev in evidence_matches:
        db.add(
            EvidenceMapping(
                statement_id=stmt.id,
                segment_id=ev.segment_id,
                matched_quote=ev.matched_quote,
                start_time=ev.start_time,
                end_time=ev.end_time,
                speaker=ev.speaker,
                match_score=ev.match_score,
                match_method=ev.match_method,
            )
        )

    assessment = verify_statement(
        stmt.text,
        seg_dicts,
        evidence=evidence_matches,
        is_missing_placeholder=stmt.is_missing_placeholder,
    )
    if assessment.status in ("UNSUPPORTED", "CONTRADICTED", "PARTIALLY_SUPPORTED"):
        stmt.needs_doctor_verification = True

    db.add(
        VerificationResult(
            statement_id=stmt.id,
            status=assessment.status,
            confidence=assessment.confidence,
            rationale=assessment.rationale,
            conflicting_quote=assessment.conflicting_quote,
        )
    )
