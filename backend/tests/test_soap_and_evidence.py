from app.data.synthetic_dataset import get_scenario_by_key
from app.services.clinical_extractor import extract_clinical_information
from app.services.evidence_engine import link_statement_to_transcript
from app.services.soap_generator import generate_soap_note
from app.services.verifier import verify_statement


def _to_segments(scenario_key: str):
    sc = get_scenario_by_key(scenario_key)
    return [
        {
            "id": f"{scenario_key}-{idx}",
            "segment_index": idx,
            "speaker": s["speaker"],
            "start_time": s["start_time"],
            "end_time": s["end_time"],
            "text": s["text"],
            "confidence": s.get("confidence"),
        }
        for idx, s in enumerate(sc["segments"])
    ]


def test_soap_does_not_fabricate_missing_allergies_or_vitals():
    # Abdominal pain scenario never discusses allergies
    segs = _to_segments("abdominal_pain")
    ext = extract_clinical_information(segs, language_mode="hinglish")
    soap = generate_soap_note(ext)
    assert "Allergy History" in soap.missing_sections
    allergy_stmts = [s for s in soap.statements if s.subsection == "Allergy History"]
    assert allergy_stmts and allergy_stmts[0].is_missing_placeholder is True
    assert "not mentioned" in allergy_stmts[0].text.lower()


def test_independent_evidence_linking_hinglish():
    segs = _to_segments("fever_cough")
    matches = link_statement_to_transcript("Fever for 3 days.", segs)
    assert len(matches) >= 1
    assert "bukhar" in matches[0].matched_quote.lower()

    # Unmentioned finding must yield zero evidence links
    no_matches = link_statement_to_transcript("Blood pressure is normal at 120/80 mmHg.", segs)
    assert no_matches == []


def test_verifier_detects_unsupported_and_contradicted_findings():
    fever_segs = _to_segments("fever_cough")
    # Unsupported: BP never mentioned
    v_bp = verify_statement("Blood pressure is normal at 120/80 mmHg.", fever_segs)
    assert v_bp.status == "UNSUPPORTED"

    # Contradicted: Doctor asked about diabetes, patient denied it
    v_dm = verify_statement("Patient has Type 2 Diabetes.", fever_segs)
    assert v_dm.status == "CONTRADICTED"

    # Contradicted: Patient explicitly denied allergy
    v_alg = verify_statement("Patient has penicillin allergy.", fever_segs)
    assert v_alg.status == "CONTRADICTED"

    # Supported: Fever 3 days
    v_fev = verify_statement("Fever for 3 days.", fever_segs)
    assert v_fev.status == "SUPPORTED"

    # Diabetes adherence contradiction
    dm_segs = _to_segments("diabetes_followup")
    v_adh = verify_statement("Patient is taking Metformin regularly with no missed doses.", dm_segs)
    assert v_adh.status == "CONTRADICTED"

    # Hypertension BP numeric contradiction & normal claim contradiction
    htn_segs = _to_segments("hypertension_followup")
    assert verify_statement("Blood Pressure: 120/80 mmHg", htn_segs).status == "CONTRADICTED"
    assert verify_statement("Blood pressure is normal.", htn_segs).status == "UNSUPPORTED"
    assert verify_statement("Blood Pressure: 154/96 mmHg", htn_segs).status == "SUPPORTED"
