from typing import Any, Dict, List
from pydantic import BaseModel, Field

from app.services.clinical_extractor import ClinicalExtractionBundle


class DraftSOAPStatement(BaseModel):
    section: str  # S | O | A | P
    subsection: str
    text: str
    is_missing_placeholder: bool = False
    hint_segment_ids: List[str] = Field(default_factory=list)


class DraftSOAPNote(BaseModel):
    statements: List[DraftSOAPStatement] = Field(default_factory=list)
    missing_sections: List[str] = Field(default_factory=list)
    generation_provider: str = "local_nlp"


def generate_soap_note(extraction: ClinicalExtractionBundle) -> DraftSOAPNote:
    """
    Constructs a strictly evidence-grounded SOAP note from extracted clinical entities.
    CRITICAL SAFETY RULE:
    - Never fabricates normal findings for missing vitals, exams, allergies, or diagnoses.
    - Explicitly marks unmentioned sections as 'Not recorded in consultation' and flags them in missing_sections.
    """
    by_cat: Dict[str, List[Any]] = {}
    for ent in extraction.entities:
        by_cat.setdefault(ent.category, []).append(ent)

    statements: List[DraftSOAPStatement] = []
    missing_sections: List[str] = []

    def add_stmt(section: str, subsection: str, text: str, seg_id: str | None = None, is_missing: bool = False):
        statements.append(
            DraftSOAPStatement(
                section=section,
                subsection=subsection,
                text=text,
                is_missing_placeholder=is_missing,
                hint_segment_ids=[seg_id] if seg_id else [],
            )
        )

    # --- S: SUBJECTIVE ---
    if by_cat.get("chief_complaint"):
        for item in by_cat["chief_complaint"]:
            add_stmt("S", "Chief Complaint", item.extracted_value, item.segment_id)
    else:
        missing_sections.append("Chief Complaint")
        add_stmt("S", "Chief Complaint", "Not recorded in consultation — review required.", is_missing=True)

    for item in by_cat.get("hpi", []):
        add_stmt("S", "History of Present Illness", item.extracted_value, item.segment_id)

    for item in by_cat.get("past_medical_history", []):
        add_stmt("S", "Past Medical History", item.extracted_value, item.segment_id)

    for item in by_cat.get("medication_history", []):
        add_stmt("S", "Medication History", item.extracted_value, item.segment_id)

    if by_cat.get("allergy_history"):
        for item in by_cat["allergy_history"]:
            add_stmt("S", "Allergy History", item.extracted_value, item.segment_id)
    else:
        missing_sections.append("Allergy History")
        add_stmt("S", "Allergy History", "Not mentioned in consultation.", is_missing=True)

    for item in by_cat.get("family_history", []):
        add_stmt("S", "Family History", item.extracted_value, item.segment_id)

    # --- O: OBJECTIVE ---
    has_objective = False
    if by_cat.get("vital"):
        has_objective = True
        for item in by_cat["vital"]:
            add_stmt("O", "Vital Signs", item.extracted_value, item.segment_id)
    else:
        missing_sections.append("Vital Signs")
        add_stmt("O", "Vital Signs", "Not recorded in consultation (do not assume normal).", is_missing=True)

    if by_cat.get("examination_finding"):
        has_objective = True
        for item in by_cat["examination_finding"]:
            add_stmt("O", "Physical Examination", item.extracted_value, item.segment_id)
    else:
        missing_sections.append("Physical Examination")
        if has_objective:
            add_stmt("O", "Physical Examination", "Not recorded in consultation.", is_missing=True)
        else:
            add_stmt("O", "Physical Examination", "No physical examination findings documented.", is_missing=True)

    # --- A: ASSESSMENT ---
    if by_cat.get("diagnosis"):
        for item in by_cat["diagnosis"]:
            label = item.extracted_value
            if item.evidence_status == "unconfirmed_interpretation" and "suspected" not in label.lower():
                label = f"Suspected: {label} (unconfirmed)"
            add_stmt("A", "Clinical Assessment / Diagnosis", label, item.segment_id)
    else:
        missing_sections.append("Clinical Assessment / Diagnosis")
        add_stmt(
            "A",
            "Clinical Assessment / Diagnosis",
            "No explicit diagnosis stated by doctor — requires physician assessment.",
            is_missing=True,
        )

    # --- P: PLAN ---
    if extraction.prescriptions:
        for rx in extraction.prescriptions:
            parts = [rx.medication_name]
            if rx.dosage:
                parts.append(rx.dosage)
            if rx.route:
                parts.append(f"[{rx.route}]")
            if rx.frequency:
                parts.append(f"— {rx.frequency}")
            if rx.duration:
                parts.append(f"for {rx.duration}")
            if rx.instructions:
                parts.append(f"({rx.instructions})")
            add_stmt("P", "Prescription", " ".join(parts), rx.segment_id)
    elif by_cat.get("prescription"):
        for item in by_cat["prescription"]:
            add_stmt("P", "Prescription", item.extracted_value, item.segment_id)
    else:
        missing_sections.append("Prescriptions")
        add_stmt("P", "Prescription", "No medications explicitly prescribed in transcript.", is_missing=True)

    for item in by_cat.get("treatment_plan", []):
        sub = "Investigations" if "investigation" in item.extracted_value.lower() else "Advice & Management"
        add_stmt("P", sub, item.extracted_value, item.segment_id)

    if by_cat.get("follow_up"):
        for item in by_cat["follow_up"]:
            add_stmt("P", "Follow-up", item.extracted_value, item.segment_id)
    else:
        missing_sections.append("Follow-up Instructions")
        add_stmt("P", "Follow-up", "Follow-up schedule not mentioned in consultation.", is_missing=True)

    return DraftSOAPNote(
        statements=statements,
        missing_sections=missing_sections,
        generation_provider=extraction.provider,
    )
