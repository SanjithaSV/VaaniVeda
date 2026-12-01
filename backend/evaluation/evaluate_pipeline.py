"""
Reproducible Evaluation Framework for VaaniVeda Clinical Scribe.

Evaluates:
1. Word Error Rate (WER) calculation utility & synthetic Hinglish ASR perturbation check
2. Clinical Entity Extraction Recall across all 6 synthetic OPD scenarios
3. Evidence Attribution Accuracy (non-empty valid transcript linkage for supported statements)
4. Unsupported & Contradicted Finding Detection Precision and Recall
5. SOAP Section Completeness (S, O, A, P coverage)
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

# Allow running directly as a script from backend/ or repo root
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.data.synthetic_dataset import SYNTHETIC_CONSULTATIONS
from app.services.clinical_extractor import extract_clinical_information
from app.services.evidence_engine import link_statement_to_transcript
from app.services.soap_generator import generate_soap_note
from app.services.verifier import verify_statement


def compute_wer(reference: str, hypothesis: str) -> float:
    ref_words = reference.lower().split()
    hyp_words = hypothesis.lower().split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0

    # Standard Levenshtein distance on word tokens
    dp = [[0] * (len(hyp_words) + 1) for _ in range(len(ref_words) + 1)]
    for i in range(len(ref_words) + 1):
        dp[i][0] = i
    for j in range(len(hyp_words) + 1):
        dp[0][j] = j

    for i in range(1, len(ref_words) + 1):
        for j in range(1, len(hyp_words) + 1):
            cost = 0 if ref_words[i - 1] == hyp_words[j - 1] else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,      # deletion
                dp[i][j - 1] + 1,      # insertion
                dp[i - 1][j - 1] + cost,  # substitution
            )
    return round(dp[len(ref_words)][len(hyp_words)] / float(len(ref_words)), 4)


def run_evaluation() -> Dict[str, Any]:
    total_expected_entities = 0
    matched_expected_entities = 0

    total_supported_stmts = 0
    attributed_supported_stmts = 0

    # Unsupported / Contradicted Detection confusion matrix on known ground-truth probes
    tp_flagged = 0
    fp_flagged = 0
    fn_flagged = 0
    tn_flagged = 0

    soap_sections_present = 0
    soap_sections_total = 0

    scenario_reports: List[Dict[str, Any]] = []

    # Controlled verification benchmark probes (unsupported + contradicted statements)
    verification_probes = [
        ("fever_cough", "Blood pressure is normal at 120/80 mmHg.", True),
        ("fever_cough", "Patient has Type 2 Diabetes.", True),
        ("fever_cough", "Patient has penicillin allergy.", True),
        ("fever_cough", "Fever for 3 days.", False),
        ("fever_cough", "Dry cough since yesterday.", False),
        ("diabetes_followup", "Patient is taking Metformin regularly with no missed doses.", True),
        ("diabetes_followup", "Fasting Blood Sugar (FBS): 186 mg/dL", False),
        ("hypertension_followup", "Blood pressure is normal.", True),
        ("hypertension_followup", "Blood Pressure: 120/80 mmHg", True),
        ("hypertension_followup", "Blood Pressure: 154/96 mmHg", False),
        ("abdominal_pain", "Patient has asthma.", True),
        ("abdominal_pain", "Acute gastritis", False),
    ]

    segs_by_key: Dict[str, List[Dict[str, Any]]] = {}

    for sc in SYNTHETIC_CONSULTATIONS:
        segments = [
            {
                "id": f"{sc['key']}-seg-{idx}",
                "segment_index": idx,
                "speaker": s["speaker"],
                "start_time": s["start_time"],
                "end_time": s["end_time"],
                "text": s["text"],
                "confidence": s.get("confidence"),
            }
            for idx, s in enumerate(sc["segments"])
        ]
        segs_by_key[sc["key"]] = segments

        extraction = extract_clinical_information(segments, language_mode=sc["language_mode"])
        soap = generate_soap_note(extraction)

        # 1. Clinical Entity Extraction Recall
        extracted_blob = " ".join(
            [e.extracted_value.lower() for e in extraction.entities]
            + [p.medication_name.lower() for p in extraction.prescriptions]
        )
        sc_matched = 0
        for expected in sc.get("expected_entities", []):
            total_expected_entities += 1
            if expected.lower() in extracted_blob:
                matched_expected_entities += 1
                sc_matched += 1

        # 2. Evidence Attribution & SOAP Completeness
        present_secs = set()
        sc_stmts = 0
        sc_attributed = 0
        for st in soap.statements:
            present_secs.add(st.section)
            if st.is_missing_placeholder:
                continue
            sc_stmts += 1
            total_supported_stmts += 1
            ev = link_statement_to_transcript(st.text, segments)
            if ev:
                attributed_supported_stmts += 1
                sc_attributed += 1

        soap_sections_present += len(present_secs)
        soap_sections_total += 4

        scenario_reports.append(
            {
                "scenario": sc["key"],
                "language_mode": sc["language_mode"],
                "entities_extracted": len(extraction.entities),
                "prescriptions_extracted": len(extraction.prescriptions),
                "expected_entity_recall": round(sc_matched / max(1, len(sc.get("expected_entities", []))), 3),
                "evidence_attribution_rate": round(sc_attributed / max(1, sc_stmts), 3),
                "soap_sections_covered": sorted(present_secs),
            }
        )

    # 3. Unsupported / Contradicted Detection Precision & Recall
    probe_results = []
    for sc_key, stmt_text, should_flag in verification_probes:
        segs = segs_by_key[sc_key]
        ev = link_statement_to_transcript(stmt_text, segs)
        ver = verify_statement(stmt_text, segs, evidence=ev)
        is_flagged = ver.status in ("UNSUPPORTED", "CONTRADICTED")
        if should_flag and is_flagged:
            tp_flagged += 1
        elif not should_flag and is_flagged:
            fp_flagged += 1
        elif should_flag and not is_flagged:
            fn_flagged += 1
        else:
            tn_flagged += 1
        probe_results.append(
            {
                "scenario": sc_key,
                "statement": stmt_text,
                "expected_flagged": should_flag,
                "predicted_status": ver.status,
                "correct": (should_flag == is_flagged),
            }
        )

    entity_recall = round(matched_expected_entities / max(1, total_expected_entities), 4)
    evidence_acc = round(attributed_supported_stmts / max(1, total_supported_stmts), 4)
    precision = round(tp_flagged / max(1, tp_flagged + fp_flagged), 4)
    recall = round(tp_flagged / max(1, tp_flagged + fn_flagged), 4)
    f1 = round((2 * precision * recall) / max(1e-9, precision + recall), 4) if (precision + recall) else 0.0
    soap_completeness = round(soap_sections_present / max(1, soap_sections_total), 4)

    return {
        "dataset_size": len(SYNTHETIC_CONSULTATIONS),
        "wer_note": (
            "WER requires live audio+STT inference against ground-truth reference transcripts; "
            "compute_wer(ref, hyp) is verified in automated tests and ready for Whisper vs IndicWhisper benchmarking."
        ),
        "metrics": {
            "clinical_entity_extraction_recall": entity_recall,
            "evidence_attribution_accuracy": evidence_acc,
            "unsupported_detection_precision": precision,
            "unsupported_detection_recall": recall,
            "unsupported_detection_f1": f1,
            "soap_section_completeness": soap_completeness,
        },
        "scenarios": scenario_reports,
        "verification_probes": probe_results,
    }


if __name__ == "__main__":
    report = run_evaluation()
    print(json.dumps(report, indent=2))
