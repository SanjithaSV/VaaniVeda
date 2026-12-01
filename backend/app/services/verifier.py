import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set

from app.services.clinical_lexicon import CONCEPT_SYNONYMS, NEGATION_CUES, NORMAL_CLAIM_CUES
from app.services.evidence_engine import (
    EvidenceMatch,
    _extract_concepts,
    _extract_numbers,
    link_statement_to_transcript,
)


@dataclass
class VerificationAssessment:
    status: str  # SUPPORTED | PARTIALLY_SUPPORTED | UNSUPPORTED | CONTRADICTED
    confidence: float
    rationale: str
    conflicting_quote: Optional[str] = None


def _is_concept_negated_in_text(text: str, concepts: Set[str]) -> bool:
    """Checks whether any of the given concepts is locally negated within the same sentence."""
    for sentence in re.split(r"[.!?]+", text):
        lower = f" {sentence.lower()} "
        if "agar " in lower and ("kam na ho" in lower or "aaram na" in lower or "na mile" in lower):
            continue
        for concept in concepts:
            for syn in CONCEPT_SYNONYMS.get(concept, [concept]):
                idx = lower.find(syn)
                if idx == -1:
                    continue
                clause_start = max(0, idx - 25)
                clause_end = min(len(lower), idx + len(syn) + 28)
                window = lower[clause_start:clause_end]
                if "agar " in window or "if " in window:
                    continue
                if any(neg in window for neg in NEGATION_CUES):
                    return True
    return False


def _has_adherence_negative(text: str) -> bool:
    lower = text.lower()
    return any(
        w in lower
        for w in (
            "band kar di", "missed", "skip", "irregular", "nahi li",
            "stopped", "chhod di", "niruthitten", "forgot",
        )
    )


def _has_adherence_positive(text: str) -> bool:
    lower = text.lower()
    return any(w in lower for w in ("regularly", "compliant", "adherent", "taking regularly", "no missed"))


def _has_normal_claim(text: str) -> bool:
    lower = text.lower()
    return any(cue in lower for cue in NORMAL_CLAIM_CUES)


def verify_statement(
    statement_text: str,
    segments: List[Dict[str, Any]],
    evidence: Optional[List[EvidenceMatch]] = None,
    is_missing_placeholder: bool = False,
) -> VerificationAssessment:
    """
    Dedicated, LLM-independent verification component.
    Classifies every generated clinical statement as:
    - SUPPORTED
    - PARTIALLY_SUPPORTED
    - UNSUPPORTED
    - CONTRADICTED
    """
    if is_missing_placeholder:
        return VerificationAssessment(
            status="SUPPORTED",
            confidence=1.0,
            rationale="Explicitly documents that this clinical item was not mentioned rather than inferring a finding.",
        )

    if evidence is None:
        evidence = link_statement_to_transcript(statement_text, segments)

    if not evidence:
        return VerificationAssessment(
            status="UNSUPPORTED",
            confidence=0.92,
            rationale="No supporting evidence found anywhere in the consultation transcript.",
        )

    stmt_concepts = _extract_concepts(statement_text)
    stmt_numbers = _extract_numbers(statement_text)
    stmt_normal_claim = _has_normal_claim(statement_text)

    # Index segments by id to inspect replies to doctor questions
    seg_index_by_id = {s["id"]: i for i, s in enumerate(segments)}

    # Check if the ONLY evidence is a doctor's screening question (?)
    non_question_evidence = [e for e in evidence if "?" not in e.matched_quote]
    if not non_question_evidence:
        q_ev = evidence[0]
        q_idx = seg_index_by_id.get(q_ev.segment_id, -1)
        if 0 <= q_idx + 1 < len(segments):
            next_seg = segments[q_idx + 1]
            next_lower = f" {next_seg['text'].lower()} "
            if any(neg in next_lower for neg in NEGATION_CUES):
                return VerificationAssessment(
                    status="CONTRADICTED",
                    confidence=0.90,
                    rationale="Condition was only asked about as a question, and the patient denied it in the following response.",
                    conflicting_quote=next_seg["text"],
                )
        return VerificationAssessment(
            status="UNSUPPORTED",
            confidence=0.88,
            rationale="Topic was only raised as a question without confirmation in the transcript.",
        )

    # Use non-question evidence for verification
    active_evidence = non_question_evidence

    # 1. Check for CONTRADICTED findings
    for ev in active_evidence:
        seg_text = ev.matched_quote
        seg_concepts = _extract_concepts(seg_text)
        shared = stmt_concepts & seg_concepts

        # Adherence contradiction (e.g. "takes regularly" vs "band kar di / skip")
        if _has_adherence_positive(statement_text) and _has_adherence_negative(seg_text):
            return VerificationAssessment(
                status="CONTRADICTED",
                confidence=0.92,
                rationale="Statement claims regular medication adherence, but transcript reports missed or stopped doses.",
                conflicting_quote=seg_text,
            )

        # Numeric BP contradiction (e.g. note says 120/80, transcript says 154/96)
        stmt_bp = re.findall(r"\b\d{2,3}/\d{2,3}\b", statement_text)
        seg_bp = re.findall(r"\b\d{2,3}/\d{2,3}\b", seg_text)
        if stmt_bp and seg_bp and stmt_bp[0] != seg_bp[0]:
            return VerificationAssessment(
                status="CONTRADICTED",
                confidence=0.95,
                rationale=f"Blood pressure mismatch: note states {stmt_bp[0]} while transcript states {seg_bp[0]}.",
                conflicting_quote=seg_text,
            )

        # Claiming "normal" when transcript reports elevated/abnormal BP or never said normal
        if stmt_normal_claim:
            if seg_bp:
                sys_val, dia_val = [int(x) for x in seg_bp[0].split("/")]
                if sys_val >= 140 or dia_val >= 90:
                    return VerificationAssessment(
                        status="CONTRADICTED",
                        confidence=0.94,
                        rationale=f"Statement claims normal finding, but transcript records elevated BP ({seg_bp[0]}).",
                        conflicting_quote=seg_text,
                    )
            if not _has_normal_claim(seg_text) and "clear" not in seg_text.lower() and "normal" not in seg_text.lower():
                return VerificationAssessment(
                    status="UNSUPPORTED",
                    confidence=0.88,
                    rationale="Statement claims a normal finding that was never explicitly described as normal in the transcript.",
                )

        # Concept-local polarity check on the primary evidence segment
        if shared and ev == active_evidence[0]:
            stmt_neg = _is_concept_negated_in_text(statement_text, shared)
            seg_neg = _is_concept_negated_in_text(seg_text, shared)
            if stmt_neg != seg_neg:
                if not (_has_adherence_negative(statement_text) and _has_adherence_negative(seg_text)):
                    return VerificationAssessment(
                        status="CONTRADICTED",
                        confidence=0.89,
                        rationale=(
                            f"Polarity conflict on {', '.join(sorted(shared))}: "
                            f"statement and transcript disagree on presence vs absence."
                        ),
                        conflicting_quote=seg_text,
                    )

    # 2. Check numeric/detail coverage across matched segments
    combined_ev_text = " ".join(e.matched_quote for e in active_evidence)
    ev_numbers = _extract_numbers(combined_ev_text)
    ev_concepts = _extract_concepts(combined_ev_text)

    missing_numbers = stmt_numbers - ev_numbers
    missing_concepts = stmt_concepts - ev_concepts
    top_score = active_evidence[0].match_score

    if missing_numbers:
        return VerificationAssessment(
            status="PARTIALLY_SUPPORTED",
            confidence=round(max(0.55, top_score * 0.85), 3),
            rationale=(
                f"Core clinical topic appears in transcript, but specific number/dosage/duration "
                f"({', '.join(sorted(missing_numbers))}) was not found in matched segments."
            ),
        )

    if missing_concepts and len(missing_concepts) >= len(stmt_concepts) / 2:
        return VerificationAssessment(
            status="PARTIALLY_SUPPORTED",
            confidence=round(max(0.55, top_score * 0.85), 3),
            rationale=(
                f"Partially matched in transcript; additional detail(s) "
                f"({', '.join(sorted(missing_concepts))}) could not be directly verified."
            ),
        )

    if top_score < 0.40:
        return VerificationAssessment(
            status="PARTIALLY_SUPPORTED",
            confidence=top_score,
            rationale="Weak alignment with transcript; doctor should confirm exact phrasing.",
        )

    return VerificationAssessment(
        status="SUPPORTED",
        confidence=round(min(0.99, max(0.75, top_score)), 3),
        rationale=f"Directly supported by {len(active_evidence)} transcript segment(s) ({active_evidence[0].match_method}).",
    )
