import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.models.clinical import Consultation


VITAL_LOINC_MAP = {
    "blood pressure": ("85354-9", "Blood pressure panel"),
    "temperature": ("8310-5", "Body temperature"),
    "spo2": ("59408-5", "Oxygen saturation in Arterial blood by Pulse oximetry"),
    "pulse": ("8867-4", "Heart rate"),
    "fasting blood sugar": ("1558-6", "Fasting glucose [Mass/volume] in Serum or Plasma"),
    "post-prandial blood sugar": ("1521-4", "Glucose [Mass/volume] in Serum or Plasma --2 hours post meal"),
    "hba1c": ("4548-4", "Hemoglobin A1c/Hemoglobin.total in Blood"),
}


def export_consultation_to_fhir(consultation: Consultation) -> Dict[str, Any]:
    """
    Exports a consultation to an HL7 FHIR R4 Bundle.
    STRICT SAFETY RULE:
    - Never fabricates patient identifiers, vitals, diagnoses, or prescriptions.
    - Only generates FHIR resources for information that actually exists in the consultation.
    """
    entries: List[Dict[str, Any]] = []
    encounter_iso = (
        consultation.encounter_date.isoformat()
        if consultation.encounter_date
        else datetime.now(timezone.utc).isoformat()
    )

    patient_ref = None
    if consultation.patient:
        pat = consultation.patient
        pat_res: Dict[str, Any] = {
            "resourceType": "Patient",
            "id": pat.id,
            "name": [{"text": pat.name}],
        }
        if pat.mrn:
            pat_res["identifier"] = [{"system": "urn:vaaniveda:mrn", "value": pat.mrn}]
        if pat.gender:
            gender_norm = pat.gender.lower()
            if gender_norm in ("male", "female", "other", "unknown"):
                pat_res["gender"] = gender_norm
        if pat.age is not None:
            pat_res["extension"] = [
                {
                    "url": "http://vaaniveda.local/fhir/StructureDefinition/patient-age-years",
                    "valueInteger": pat.age,
                }
            ]
        entries.append({"fullUrl": f"urn:uuid:{pat.id}", "resource": pat_res})
        patient_ref = f"Patient/{pat.id}"

    practitioner_ref = None
    if consultation.doctor:
        doc = consultation.doctor
        doc_res: Dict[str, Any] = {
            "resourceType": "Practitioner",
            "id": doc.id,
            "name": [{"text": doc.name}],
        }
        if doc.registration_number:
            doc_res["identifier"] = [
                {"system": "urn:vaaniveda:medical-registration", "value": doc.registration_number}
            ]
        entries.append({"fullUrl": f"urn:uuid:{doc.id}", "resource": doc_res})
        practitioner_ref = f"Practitioner/{doc.id}"

    # Encounter
    encounter_id = consultation.id
    encounter_res: Dict[str, Any] = {
        "resourceType": "Encounter",
        "id": encounter_id,
        "status": "finished" if consultation.approval_status == "approved" else "in-progress",
        "class": {
            "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
            "code": "AMB",
            "display": "ambulatory",
        },
        "period": {"start": encounter_iso},
        "extension": [
            {
                "url": "http://vaaniveda.local/fhir/StructureDefinition/language-mode",
                "valueString": consultation.language_mode,
            },
            {
                "url": "http://vaaniveda.local/fhir/StructureDefinition/is-demo-record",
                "valueBoolean": bool(consultation.is_demo),
            },
        ],
    }
    if patient_ref:
        encounter_res["subject"] = {"reference": patient_ref}
    if practitioner_ref:
        encounter_res["participant"] = [{"individual": {"reference": practitioner_ref}}]
    entries.append({"fullUrl": f"urn:uuid:{encounter_id}", "resource": encounter_res})
    encounter_ref = f"Encounter/{encounter_id}"

    soap = consultation.soap_note
    section_entries: Dict[str, List[Dict[str, Any]]] = {"S": [], "O": [], "A": [], "P": []}

    if soap:
        for stmt in soap.statements:
            if stmt.is_removed or stmt.is_missing_placeholder:
                continue
            ver_status = stmt.verification.status if stmt.verification else "SUPPORTED"
            # Do not export unverified unsupported/contradicted claims as confirmed clinical resources
            if ver_status in ("UNSUPPORTED", "CONTRADICTED") and not stmt.doctor_verified:
                continue

            evidence_exts = [
                {
                    "url": "http://vaaniveda.local/fhir/StructureDefinition/transcript-evidence",
                    "extension": [
                        {"url": "segmentId", "valueString": ev.segment_id},
                        {"url": "startTimeSeconds", "valueDecimal": ev.start_time},
                        {"url": "endTimeSeconds", "valueDecimal": ev.end_time},
                        {"url": "quote", "valueString": ev.matched_quote},
                    ],
                }
                for ev in stmt.evidence_mappings
            ]

            section_entries[stmt.section].append(
                {
                    "text": stmt.text,
                    "subsection": stmt.subsection,
                    "verificationStatus": ver_status,
                    "doctorVerified": bool(stmt.doctor_verified),
                    "evidence": evidence_exts,
                }
            )

            # Observation for Vitals
            if stmt.section == "O" and "vital" in stmt.subsection.lower():
                obs_id = str(uuid.uuid4())
                loinc_code, loinc_display = _match_loinc(stmt.text)
                obs_res: Dict[str, Any] = {
                    "resourceType": "Observation",
                    "id": obs_id,
                    "status": "final" if soap.is_approved else "preliminary",
                    "category": [
                        {
                            "coding": [
                                {
                                    "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                                    "code": "vital-signs",
                                    "display": "Vital Signs",
                                }
                            ]
                        }
                    ],
                    "code": {
                        "coding": [
                            {
                                "system": "http://loinc.org",
                                "code": loinc_code,
                                "display": loinc_display,
                            }
                        ],
                        "text": stmt.text,
                    },
                    "encounter": {"reference": encounter_ref},
                    "effectiveDateTime": encounter_iso,
                    "valueString": stmt.text,
                }
                if patient_ref:
                    obs_res["subject"] = {"reference": patient_ref}
                if evidence_exts:
                    obs_res["extension"] = evidence_exts
                entries.append({"fullUrl": f"urn:uuid:{obs_id}", "resource": obs_res})

            # Condition for Diagnosis / Assessment
            if stmt.section == "A":
                cond_id = str(uuid.uuid4())
                is_suspected = "suspected" in stmt.text.lower() or "unconfirmed" in stmt.text.lower()
                cond_res: Dict[str, Any] = {
                    "resourceType": "Condition",
                    "id": cond_id,
                    "clinicalStatus": {
                        "coding": [
                            {
                                "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                                "code": "active",
                            }
                        ]
                    },
                    "verificationStatus": {
                        "coding": [
                            {
                                "system": "http://terminology.hl7.org/CodeSystem/condition-ver-status",
                                "code": "provisional" if is_suspected else "confirmed",
                            }
                        ]
                    },
                    "code": {"text": stmt.text},
                    "encounter": {"reference": encounter_ref},
                    "recordedDate": encounter_iso,
                }
                if patient_ref:
                    cond_res["subject"] = {"reference": patient_ref}
                if evidence_exts:
                    cond_res["extension"] = evidence_exts
                entries.append({"fullUrl": f"urn:uuid:{cond_id}", "resource": cond_res})

            # ServiceRequest for advised Investigations
            if stmt.section == "P" and "investigation" in stmt.subsection.lower():
                sr_id = str(uuid.uuid4())
                sr_res: Dict[str, Any] = {
                    "resourceType": "ServiceRequest",
                    "id": sr_id,
                    "status": "active" if soap.is_approved else "draft",
                    "intent": "order",
                    "code": {"text": re.sub(r"^Investigation advised:\s*", "", stmt.text, flags=re.I)},
                    "encounter": {"reference": encounter_ref},
                    "authoredOn": encounter_iso,
                }
                if patient_ref:
                    sr_res["subject"] = {"reference": patient_ref}
                if practitioner_ref:
                    sr_res["requester"] = {"reference": practitioner_ref}
                if evidence_exts:
                    sr_res["extension"] = evidence_exts
                entries.append({"fullUrl": f"urn:uuid:{sr_id}", "resource": sr_res})

    # MedicationRequest for documented Prescriptions
    for rx in consultation.prescriptions:
        if rx.verification_status in ("UNSUPPORTED", "CONTRADICTED"):
            continue
        med_id = rx.id
        dosage_text = " ".join(
            p for p in [rx.dosage, rx.route, rx.frequency, f"for {rx.duration}" if rx.duration else None, rx.instructions] if p
        ).strip()
        med_res: Dict[str, Any] = {
            "resourceType": "MedicationRequest",
            "id": med_id,
            "status": "active" if (soap and soap.is_approved) else "draft",
            "intent": "order",
            "medicationCodeableConcept": {"text": rx.medication_name},
            "encounter": {"reference": encounter_ref},
            "authoredOn": encounter_iso,
        }
        if dosage_text:
            med_res["dosageInstruction"] = [{"text": dosage_text}]
        if patient_ref:
            med_res["subject"] = {"reference": patient_ref}
        if practitioner_ref:
            med_res["requester"] = {"reference": practitioner_ref}
        entries.append({"fullUrl": f"urn:uuid:{med_id}", "resource": med_res})

    # Composition (Clinical SOAP Note Document)
    if soap:
        comp_id = soap.id
        section_titles = {
            "S": "Subjective",
            "O": "Objective",
            "A": "Assessment",
            "P": "Plan",
        }
        comp_sections = []
        for sec_code in ("S", "O", "A", "P"):
            items = section_entries[sec_code]
            if not items:
                continue
            div_items = "".join(f"<li>[{i['subsection']}] {i['text']}</li>" for i in items)
            comp_sections.append(
                {
                    "title": section_titles[sec_code],
                    "code": {"text": section_titles[sec_code]},
                    "text": {
                        "status": "generated",
                        "div": f"<div xmlns=\"http://www.w3.org/1999/xhtml\"><ul>{div_items}</ul></div>",
                    },
                }
            )

        comp_res: Dict[str, Any] = {
            "resourceType": "Composition",
            "id": comp_id,
            "status": "final" if soap.is_approved else "preliminary",
            "type": {
                "coding": [
                    {
                        "system": "http://loinc.org",
                        "code": "11506-3",
                        "display": "Progress note",
                    }
                ],
                "text": "OPD SOAP Clinical Note",
            },
            "encounter": {"reference": encounter_ref},
            "date": encounter_iso,
            "title": consultation.title,
            "section": comp_sections,
        }
        if patient_ref:
            comp_res["subject"] = {"reference": patient_ref}
        if practitioner_ref:
            comp_res["author"] = [{"reference": practitioner_ref}]
        entries.insert(0, {"fullUrl": f"urn:uuid:{comp_id}", "resource": comp_res})

    return {
        "resourceType": "Bundle",
        "id": f"bundle-{consultation.id}",
        "type": "collection",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "meta": {
            "profile": ["http://hl7.org/fhir/StructureDefinition/Bundle"],
            "tag": [
                {
                    "system": "http://vaaniveda.local/fhir/tags",
                    "code": "demo-synthetic" if consultation.is_demo else "clinical-record",
                    "display": "Synthetic Demo Consultation" if consultation.is_demo else "OPD Consultation",
                }
            ],
        },
        "entry": entries,
    }


def _match_loinc(text: str):
    lower = text.lower()
    for key, pair in VITAL_LOINC_MAP.items():
        if key in lower:
            return pair
    return ("8716-3", "Vital signs")
