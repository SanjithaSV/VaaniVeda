import re
from dataclasses import dataclass
from typing import Any, Dict, List, Set

from app.services.clinical_lexicon import CONCEPT_SYNONYMS, HINDI_NUMBERS

STOPWORDS: Set[str] = {
    "the", "a", "an", "is", "are", "was", "were", "has", "have", "had", "for", "of",
    "in", "on", "at", "to", "with", "by", "from", "since", "and", "or", "patient",
    "doctor", "reported", "noted", "advised", "prescribed", "oral", "history",
    "examination", "exam", "finding", "findings", "clinical", "assessment", "suspected",
    "current", "past", "medication", "care", "advice", "dietary", "lifestyle", "supportive",
    "investigation", "follow", "up", "no", "not", "denies", "known", "mild", "moderate",
}


@dataclass
class EvidenceMatch:
    segment_id: str
    matched_quote: str
    start_time: float
    end_time: float
    speaker: str
    match_score: float
    match_method: str


def _normalize_text(text: str) -> str:
    lower = text.lower()
    tokens = re.findall(r"[a-z0-9./%°]+", lower)
    normalized = []
    for tok in tokens:
        normalized.append(HINDI_NUMBERS.get(tok, tok))
    return " ".join(normalized)


def _extract_concepts(text: str) -> Set[str]:
    lower = text.lower()
    found: Set[str] = set()
    for concept, synonyms in CONCEPT_SYNONYMS.items():
        for syn in synonyms:
            if len(syn) <= 3:
                if re.search(rf"\b{re.escape(syn)}\b", lower):
                    found.add(concept)
                    break
            else:
                if syn in lower:
                    found.add(concept)
                    break
    return found


def _extract_numbers(text: str) -> Set[str]:
    norm = _normalize_text(text)
    # Match vitals like 148/92, decimals like 101.2 or 8.1, integers like 650, 3, 5
    nums = set(re.findall(r"\b\d+(?:/\d+|\.\d+)?\b", norm))
    return nums


def _content_tokens(text: str) -> Set[str]:
    norm = _normalize_text(text)
    toks = set(re.findall(r"[a-z]{3,}", norm))
    return toks - STOPWORDS


def link_statement_to_transcript(
    statement_text: str,
    segments: List[Dict[str, Any]],
    is_missing_placeholder: bool = False,
    min_score: float = 0.30,
    max_matches: int = 3,
) -> List[EvidenceMatch]:
    """
    Independently maps a generated clinical statement to supporting transcript segments.
    Does NOT trust LLM-provided citations; computes lexical, Hinglish/Tamil-English concept,
    and numeric/dosage alignment directly against the verbatim transcript.
    """
    if is_missing_placeholder or not statement_text.strip() or not segments:
        return []

    stmt_concepts = _extract_concepts(statement_text)
    stmt_numbers = _extract_numbers(statement_text)
    stmt_tokens = _content_tokens(statement_text)

    scored: List[EvidenceMatch] = []

    for seg in segments:
        seg_text = seg.get("text") or ""
        if not seg_text.strip():
            continue

        seg_concepts = _extract_concepts(seg_text)
        seg_numbers = _extract_numbers(seg_text)
        seg_tokens = _content_tokens(seg_text)

        concept_overlap = stmt_concepts & seg_concepts
        number_overlap = stmt_numbers & seg_numbers
        token_overlap = stmt_tokens & seg_tokens

        # Compute independent alignment score
        score = 0.0
        methods: List[str] = []

        if stmt_concepts and concept_overlap:
            c_ratio = len(concept_overlap) / max(1, len(stmt_concepts))
            score += 0.55 * min(1.0, c_ratio + 0.25)
            methods.append("clinical_lexicon")

        if stmt_numbers and number_overlap:
            n_ratio = len(number_overlap) / max(1, len(stmt_numbers))
            score += 0.30 * n_ratio
            methods.append("numeric_dosage")

        if stmt_tokens and token_overlap:
            t_ratio = len(token_overlap) / max(1, len(stmt_tokens))
            score += 0.35 * min(1.0, t_ratio * 1.4)
            methods.append("lexical_overlap")

        # Require at least one meaningful clinical concept OR strong lexical/numeric overlap
        if not concept_overlap and len(token_overlap) < 2 and not (number_overlap and token_overlap):
            continue

        score = round(min(1.0, score), 3)
        if score >= min_score:
            scored.append(
                EvidenceMatch(
                    segment_id=seg["id"],
                    matched_quote=seg_text.strip(),
                    start_time=float(seg.get("start_time", 0.0)),
                    end_time=float(seg.get("end_time", 0.0)),
                    speaker=seg.get("speaker") or "Unknown",
                    match_score=score,
                    match_method="+".join(methods) or "lexical_overlap",
                )
            )

    scored.sort(key=lambda m: (-m.match_score, m.start_time))
    return scored[:max_matches]
