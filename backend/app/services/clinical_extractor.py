import re
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from app.services.clinical_lexicon import FREQUENCY_PATTERNS, HINDI_NUMBERS, NEGATION_CUES
from app.services.llm_provider import call_llm_json


class ExtractedItem(BaseModel):
    category: str
    extracted_value: str
    original_text: Optional[str] = None
    segment_id: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    speaker: Optional[str] = None
    evidence_status: str = "explicitly_stated"
    confidence: Optional[float] = 0.85


class ExtractedPrescription(BaseModel):
    medication_name: str
    dosage: Optional[str] = None
    route: Optional[str] = "Oral"
    frequency: Optional[str] = None
    duration: Optional[str] = None
    instructions: Optional[str] = None
    segment_id: Optional[str] = None
    original_text: Optional[str] = None


class ClinicalExtractionBundle(BaseModel):
    entities: List[ExtractedItem] = Field(default_factory=list)
    prescriptions: List[ExtractedPrescription] = Field(default_factory=list)
    provider: str = "local_nlp"
    warnings: List[str] = Field(default_factory=list)


EXTRACTION_SYSTEM_PROMPT = """You are a clinical documentation extraction engine for Indian OPD consultations in Hinglish, Tamil-English, or English.
STRICT SAFETY RULES:
1. Extract ONLY facts explicitly stated in the transcript. NEVER invent, assume, or infer normal values for unmentioned exams/vitals/history.
2. Preserve exact medical terms, numbers, dosages, units, and durations.
3. For every item, include the exact segment_index (integer) and verbatim original_text from that segment.
4. Distinguish evidence_status as one of: "explicitly_stated", "unconfirmed_interpretation", "not_mentioned", "contradictory".
5. Ignore doctor screening questions unless the patient explicitly confirms them.

FEW-SHOT EXAMPLE (Hinglish):
Input:
[0] Patient: Teen din se bukhar hai aur kal se sukhi khansi hai. Koi allergy nahi hai.
[1] Doctor: Temperature 101.2 degree Fahrenheit hai. Viral fever lag raha hai. Dolo 650 mg subah shaam khane ke baad 3 days le lijiye.
Output:
{
  "entities": [
    {"category": "chief_complaint", "extracted_value": "Fever (3 days)", "segment_index": 0, "original_text": "Teen din se bukhar hai aur kal se sukhi khansi hai. Koi allergy nahi hai.", "evidence_status": "explicitly_stated", "confidence": 0.95},
    {"category": "chief_complaint", "extracted_value": "Dry cough (since yesterday)", "segment_index": 0, "original_text": "Teen din se bukhar hai aur kal se sukhi khansi hai. Koi allergy nahi hai.", "evidence_status": "explicitly_stated", "confidence": 0.95},
    {"category": "allergy_history", "extracted_value": "No known drug allergies reported", "segment_index": 0, "original_text": "Teen din se bukhar hai aur kal se sukhi khansi hai. Koi allergy nahi hai.", "evidence_status": "explicitly_stated", "confidence": 0.95},
    {"category": "vital", "extracted_value": "Temperature: 101.2 °F", "segment_index": 1, "original_text": "Temperature 101.2 degree Fahrenheit hai. Viral fever lag raha hai. Dolo 650 mg subah shaam khane ke baad 3 days le lijiye.", "evidence_status": "explicitly_stated", "confidence": 0.98},
    {"category": "diagnosis", "extracted_value": "Suspected Viral fever", "segment_index": 1, "original_text": "Temperature 101.2 degree Fahrenheit hai. Viral fever lag raha hai. Dolo 650 mg subah shaam khane ke baad 3 days le lijiye.", "evidence_status": "unconfirmed_interpretation", "confidence": 0.92}
  ],
  "prescriptions": [
    {"medication_name": "Paracetamol (Dolo)", "dosage": "650 mg", "route": "Oral", "frequency": "Twice daily (BD)", "duration": "3 days", "instructions": "After food", "segment_index": 1, "original_text": "Dolo 650 mg subah shaam khane ke baad 3 days le lijiye."}
  ]
}

Return ONLY valid JSON matching the exact schema above."""


def _normalize_hinglish_numbers(text: str) -> str:
    tokens = text.split()
    out = []
    for tok in tokens:
        clean = re.sub(r"[^a-zA-Z0-9]", "", tok.lower())
        if clean in HINDI_NUMBERS:
            out.append(HINDI_NUMBERS[clean])
        else:
            out.append(tok)
    return " ".join(out)


def _extract_duration(text: str) -> Optional[str]:
    norm = _normalize_hinglish_numbers(text.lower())
    m = re.search(r"\b(\d+)\s*(days?|weeks?|months?|years?)\b", norm)
    if m:
        num, unit = m.group(1), m.group(2)
        if num == "1" and unit.endswith("s"):
            unit = unit[:-1]
        return f"{num} {unit}"
    if "yesterday" in norm:
        return "since yesterday"
    if "today" in norm and ("subah" in text.lower() or "morning" in norm):
        return "since this morning"
    return None


def _extract_frequency(text: str) -> Optional[str]:
    lower = text.lower()
    for pat, label in FREQUENCY_PATTERNS:
        if re.search(pat, lower):
            return label
    return None


def _is_negated_around(text: str, keyword: str) -> bool:
    # Restrict negation check to the same sentence containing the keyword
    for sentence in re.split(r"[.!?]+", text):
        lower = f" {sentence.lower()} "
        idx = lower.find(keyword.lower())
        if idx == -1:
            continue
        prefix = lower[max(0, idx - 35) : idx]
        if "agar " in prefix or "if " in prefix:
            return False
        window = lower[max(0, idx - 30) : min(len(lower), idx + len(keyword) + 35)]
        if "kam na ho" in window or "aaram na" in window:
            return False
        return any(neg in window for neg in NEGATION_CUES)
    return False


def extract_clinical_information(
    segments: List[Dict[str, Any]],
    language_mode: str = "hinglish",
) -> ClinicalExtractionBundle:
    """
    Runs structured clinical extraction using external LLM if configured,
    with strict Pydantic validation and transparent fallback to deterministic local_nlp.
    """
    if not segments:
        return ClinicalExtractionBundle(
            entities=[],
            prescriptions=[],
            provider="local_nlp",
            warnings=["Transcript is empty; no clinical findings could be extracted."],
        )

    # Attempt external LLM if configured
    transcript_lines = [
        f"[{seg['segment_index']}] ({seg['start_time']:.1f}s-{seg['end_time']:.1f}s) {seg['speaker']}: {seg['text']}"
        for seg in segments
    ]
    user_prompt = (
        f"Language mode: {language_mode}\n"
        f"Transcript:\n" + "\n".join(transcript_lines)
    )
    llm_data, provider_name, llm_error = call_llm_json(EXTRACTION_SYSTEM_PROMPT, user_prompt)

    warnings: List[str] = []
    if llm_error:
        warnings.append(f"{llm_error} Falling back to deterministic local_nlp extraction.")

    if llm_data and isinstance(llm_data, dict):
        try:
            llm_bundle = _parse_llm_extraction(llm_data, segments, provider_name, warnings)
            # Hybrid safeguard: merge any exact deterministic vitals (BP, SpO2, Temp, FBS, HbA1c) missed by the LLM
            local_bundle = _extract_local_nlp(segments, [])
            existing_vitals = {
                e.extracted_value.lower() for e in llm_bundle.entities if e.category == "vital"
            }
            for ent in local_bundle.entities:
                if ent.category == "vital" and ent.extracted_value.lower() not in existing_vitals:
                    llm_bundle.entities.append(ent)
                    existing_vitals.add(ent.extracted_value.lower())
            return llm_bundle
        except Exception as exc:
            warnings.append(f"Structured validation of LLM output failed ({exc}); used local_nlp fallback.")

    return _extract_local_nlp(segments, warnings)


def _parse_llm_extraction(
    data: Dict[str, Any],
    segments: List[Dict[str, Any]],
    provider: str,
    warnings: List[str],
) -> ClinicalExtractionBundle:
    seg_by_idx = {s["segment_index"]: s for s in segments}
    entities: List[ExtractedItem] = []
    for raw in data.get("entities", []):
        if not isinstance(raw, dict) or not raw.get("extracted_value"):
            continue
        seg = seg_by_idx.get(raw.get("segment_index"))
        entities.append(
            ExtractedItem(
                category=str(raw.get("category", "hpi")),
                extracted_value=str(raw["extracted_value"]).strip(),
                original_text=str(raw.get("original_text") or (seg["text"] if seg else "")).strip() or None,
                segment_id=seg["id"] if seg else None,
                start_time=seg["start_time"] if seg else None,
                end_time=seg["end_time"] if seg else None,
                speaker=seg["speaker"] if seg else None,
                evidence_status=str(raw.get("evidence_status", "explicitly_stated")),
                confidence=float(raw.get("confidence", 0.85)),
            )
        )

    prescriptions: List[ExtractedPrescription] = []
    for raw in data.get("prescriptions", []):
        if not isinstance(raw, dict) or not raw.get("medication_name"):
            continue
        seg = seg_by_idx.get(raw.get("segment_index"))
        prescriptions.append(
            ExtractedPrescription(
                medication_name=str(raw["medication_name"]).strip(),
                dosage=raw.get("dosage"),
                route=raw.get("route") or "Oral",
                frequency=raw.get("frequency"),
                duration=raw.get("duration"),
                instructions=raw.get("instructions"),
                segment_id=seg["id"] if seg else None,
                original_text=str(raw.get("original_text") or (seg["text"] if seg else "")).strip() or None,
            )
        )

    return ClinicalExtractionBundle(
        entities=entities,
        prescriptions=prescriptions,
        provider=provider,
        warnings=warnings,
    )


# --- Deterministic Hinglish & Tamil-English Local Clinical NLP Extractor ---

SYMPTOM_PATTERNS: List[Tuple[str, str]] = [
    (r"\b(bukhar|bukhaar|fever|kaichal|kachaal)\b", "Fever"),
    (r"\b(sukhi khansi|dry cough)\b", "Dry cough"),
    (r"\b(khansi|khaansi|cough|irumal)\b", "Cough"),
    (r"\b(gale mein dard|gala kharab|sore throat|throat pain|thondai vali)\b", "Sore throat"),
    (r"\b(zukam|zukaam|sardi|runny nose|cold|sali)\b", "Cold / nasal congestion"),
    (r"\b(sir dard|sar dard|sir mein dard|headache|thalai vali)\b", "Headache"),
    (r"\b(chakkar|dizziness|dizzy|giddiness|vertigo|mayakkam)\b", "Dizziness / vertigo"),
    (r"\b(pet dard|pet mein dard|abdominal pain|stomach pain|epigastric pain|vayiru vali)\b", "Abdominal pain"),
    (r"\b(acidity|jalan|heartburn|burning sensation)\b", "Acidity / epigastric burning"),
    (r"\b(ulti|vomiting|vomit|vaanthi)\b", "Vomiting"),
    (r"\b(nausea|ji machal)\b", "Nausea"),
    (r"\b(loose motion|loose motions|diarrhea|dast)\b", "Loose motions / diarrhea"),
    (r"\b(badan dard|body ache|myalgia|udal vali)\b", "Body ache"),
    (r"\b(kamzori|weakness|fatigue|thakan)\b", "Weakness / fatigue"),
    (r"\b(saans phool|breathlessness|shortness of breath|moochu thinaral)\b", "Shortness of breath"),
    (r"\b(seene mein dard|chest pain|nenju vali)\b", "Chest pain"),
    (r"\b(baar baar peshab|frequent urination|polyuria|zyada pyaas|excessive thirst)\b", "Frequent urination / increased thirst"),
    (r"\b(pairon mein jhunjhuni|tingling|numbness)\b", "Tingling / numbness in extremities"),
]

MEDICATION_CATALOG: List[Tuple[str, str]] = [
    (r"\b(dolo\s*650|paracetamol|crocin|pcm)\b", "Paracetamol (Dolo)"),
    (r"\b(azithromycin|azithral|azee)\b", "Azithromycin"),
    (r"\b(cetirizine|levocetirizine|cetzine|okacet)\b", "Cetirizine"),
    (r"\b(pantoprazole|pan[\s\-]*40|pan[\s\-]*d|pantocid)\b", "Pantoprazole"),
    (r"\b(ondansetron|emeset|vomikind)\b", "Ondansetron"),
    (r"\b(metformin|glycomet)\b", "Metformin"),
    (r"\b(glimepiride|amaryl)\b", "Glimepiride"),
    (r"\b(amlodipine|amlodac|amlong|stamlo)\b", "Amlodipine"),
    (r"\b(telmisartan|telma|telmikind)\b", "Telmisartan"),
    (r"\b(betahistine|vertin)\b", "Betahistine"),
    (r"\b(drotaverine|drotin)\b", "Drotaverine"),
    (r"\b(ors|electral)\b", "Oral Rehydration Salts (ORS)"),
    (r"\b(cough syrup|dextromethorphan|benadryl|grilinctus|ascoril)\b", "Cough Syrup"),
    (r"\b(sumatriptan|naproxen|ibuprofen)\b", "Analgesic / Anti-migraine"),
]

DIAGNOSIS_PATTERNS: List[Tuple[str, str]] = [
    (r"\b(viral fever|viral upper respiratory|viral uri|viral infection)\b", "Viral fever / Upper respiratory tract infection"),
    (r"\b(acute gastritis|gastritis|acid peptic disease|gerd)\b", "Acute gastritis / Acid peptic disease"),
    (r"\b(acute gastroenteritis|gastroenteritis|food poisoning)\b", "Acute gastroenteritis"),
    (r"\b(uncontrolled hypertension|hypertension|high blood pressure)\b", "Hypertension"),
    (r"\b(uncontrolled diabetes|type 2 diabetes|diabetes mellitus|t2dm)\b", "Type 2 Diabetes Mellitus"),
    (r"\b(migraine|tension headache)\b", "Migraine / Tension-type headache"),
    (r"\b(benign paroxysmal positional vertigo|bppv|vertigo)\b", "Peripheral vertigo / BPPV"),
    (r"\b(bronchitis|acute bronchitis)\b", "Acute bronchitis"),
    (r"\b(pharyngitis|tonsillitis)\b", "Acute pharyngitis"),
]

INVESTIGATION_PATTERNS: List[Tuple[str, str]] = [
    (r"\b(cbc|complete blood count)\b", "Complete Blood Count (CBC)"),
    (r"\b(hba1c|a1c)\b", "HbA1c"),
    (r"\b(fbs|fasting blood sugar|fasting sugar|khali pet sugar)\b", "Fasting Blood Sugar (FBS)"),
    (r"\b(ppbs|post prandial)\b", "Post-Prandial Blood Sugar (PPBS)"),
    (r"\b(lipid profile|cholesterol)\b", "Lipid Profile"),
    (r"\b(kft|kidney function|serum creatinine|creatinine)\b", "Kidney Function Test (KFT / Creatinine)"),
    (r"\b(lft|liver function)\b", "Liver Function Test (LFT)"),
    (r"\b(ecg|ekg)\b", "Electrocardiogram (ECG)"),
    (r"\b(ultrasound|usg abdomen|sonography)\b", "Ultrasound (USG) Abdomen"),
    (r"\b(dengue|ns1|malaria)\b", "Dengue NS1 / Malaria Antigen test"),
    (r"\b(urine routine|urine test)\b", "Urine Routine Examination"),
]


def _extract_local_nlp(
    segments: List[Dict[str, Any]], warnings: List[str]
) -> ClinicalExtractionBundle:
    entities: List[ExtractedItem] = []
    prescriptions: List[ExtractedPrescription] = []
    seen_entity_keys = set()
    seen_rx_keys = set()

    def add_entity(
        category: str,
        value: str,
        seg: Dict[str, Any],
        status: str = "explicitly_stated",
        confidence: float = 0.88,
    ):
        key = (category, value.lower(), seg.get("id"))
        if key in seen_entity_keys:
            return
        seen_entity_keys.add(key)
        entities.append(
            ExtractedItem(
                category=category,
                extracted_value=value,
                original_text=seg["text"],
                segment_id=seg.get("id"),
                start_time=seg.get("start_time"),
                end_time=seg.get("end_time"),
                speaker=seg.get("speaker"),
                evidence_status=status,
                confidence=confidence,
            )
        )

    for seg in segments:
        text = seg["text"]
        lower = text.lower()
        speaker = (seg.get("speaker") or "Unknown").lower()

        # 1. Vitals extraction
        bp_match = re.search(r"\b(?:bp|blood pressure)?\s*(?:is|hai|aaya|around)?\s*(\d{2,3}\s*/\s*\d{2,3})\s*(?:mmhg)?\b", lower)
        if bp_match:
            bp_val = bp_match.group(1).replace(" ", "")
            add_entity("vital", f"Blood Pressure: {bp_val} mmHg", seg, confidence=0.95)

        temp_match = re.search(r"\b(9[7-9](?:\.\d)?|10[0-5](?:\.\d)?)\s*(?:°?f|degree|degrees|fahrenheit)?\b", lower)
        if temp_match and any(w in lower for w in ("temp", "bukhar", "fever", "degree", "°f", "thermometer", "kaichal")):
            add_entity("vital", f"Temperature: {temp_match.group(1)} °F", seg, confidence=0.93)

        spo2_match = re.search(r"\b(?:spo2|oxygen|saturation)[^\d]{0,12}(\d{2,3})\s*%?", lower)
        if spo2_match:
            add_entity("vital", f"SpO2: {spo2_match.group(1)}%", seg, confidence=0.95)

        pulse_match = re.search(r"\b(?:pulse|heart rate|hr)[^\d]{0,12}(\d{2,3})\s*(?:bpm|per minute|/min)?", lower)
        if pulse_match:
            add_entity("vital", f"Pulse: {pulse_match.group(1)} bpm", seg, confidence=0.94)

        fbs_match = re.search(r"\b(?:fbs|fasting(?: blood)? sugar)[^\d]{0,15}(\d{2,3})\s*(?:mg/dl)?", lower)
        if fbs_match:
            add_entity("vital", f"Fasting Blood Sugar (FBS): {fbs_match.group(1)} mg/dL", seg, confidence=0.94)

        ppbs_match = re.search(r"\b(?:ppbs|post[\s\-]?prandial(?: sugar)?)[^\d]{0,15}(\d{2,3})\s*(?:mg/dl)?", lower)
        if ppbs_match:
            add_entity("vital", f"Post-Prandial Blood Sugar (PPBS): {ppbs_match.group(1)} mg/dL", seg, confidence=0.94)

        hba1c_match = re.search(r"\bhba1c[^\d]{0,12}(\d{1,2}(?:\.\d)?)\s*%?", lower)
        if hba1c_match:
            add_entity("vital", f"HbA1c: {hba1c_match.group(1)}%", seg, confidence=0.95)

        # 2. Symptoms / Chief Complaints & HPI
        duration = _extract_duration(text)
        is_doctor_question = speaker == "doctor" and "?" in text
        for pat, label in SYMPTOM_PATTERNS:
            m = re.search(pat, lower)
            if m:
                matched_word = m.group(0)
                if is_doctor_question:
                    continue
                if "agar " in lower and ("kam na ho" in lower or "na mile" in lower):
                    continue
                if _is_negated_around(text, matched_word):
                    add_entity("hpi", f"Denies {label.lower()}", seg, confidence=0.86)
                else:
                    val = f"{label} ({duration})" if duration else label
                    cat = "chief_complaint" if seg["segment_index"] <= 4 else "hpi"
                    add_entity(cat, val, seg, confidence=0.90)

        # 3. Past Medical History (skip doctor screening questions)
        if not is_doctor_question and any(w in lower for w in ("saal se", "years", "known case", "history of", "pehle se", "varusham", "pichle")):
            if any(w in lower for w in ("diabetes", "sugar", "diabetic", "sarkarai")):
                dur = _extract_duration(text)
                add_entity(
                    "past_medical_history",
                    f"History of Diabetes Mellitus{f' ({dur})' if dur else ''}",
                    seg,
                    confidence=0.90,
                )
            if any(w in lower for w in ("hypertension", "high bp", "bp ki dawai", "bp problem", "blood pressure")):
                dur = _extract_duration(text)
                add_entity(
                    "past_medical_history",
                    f"History of Hypertension{f' ({dur})' if dur else ''}",
                    seg,
                    confidence=0.90,
                )
            if any(w in lower for w in ("asthma", "thyroid", "heart disease", "migraine")):
                for cond in ("asthma", "thyroid", "heart disease", "migraine"):
                    if cond in lower:
                        add_entity("past_medical_history", f"History of {cond.title()}", seg, confidence=0.88)

        # 4. Allergy History (skip doctor screening questions)
        if not is_doctor_question and any(w in lower for w in ("allergy", "allergic", "reaction", "elergy")):
            if any(neg in lower for neg in ("nahi", "nahin", "no ", "none", "illai", "illa", "no known")):
                add_entity("allergy_history", "No known drug allergies reported", seg, confidence=0.92)
            else:
                add_entity("allergy_history", f"Allergy reported: {text}", seg, confidence=0.88)

        # 5. Family History
        if not is_doctor_question and any(w in lower for w in ("father", "mother", "papa", "mummy", "parents", "family history", "family mein", "appa", "amma")):
            add_entity("family_history", f"Family history mentioned: {text}", seg, confidence=0.86)

        # 6. Examination Findings (Doctor utterances)
        if speaker == "doctor" or any(w in lower for w in ("examination", "on exam", "chest", "throat", "abdomen", "auscultation", "tender")):
            if any(w in lower for w in ("chest clear", "lungs clear", "bilateral air entry", "no crepitations", "no wheeze")):
                add_entity("examination_finding", "Chest auscultation: Chest clear", seg, confidence=0.92)
            if any(w in lower for w in ("throat congested", "pharynx congested", "tonsils enlarged", "red throat", "gala laal")):
                add_entity("examination_finding", "Throat examination: Congested pharynx", seg, confidence=0.91)
            if any(w in lower for w in ("epigastric tenderness", "mild tenderness", "abdomen soft", "pet soft", "tenderness")):
                if "epigastric" in lower:
                    add_entity("examination_finding", "Abdominal exam: Mild epigastric tenderness", seg, confidence=0.92)
                elif "soft" in lower:
                    add_entity("examination_finding", "Abdominal exam: Soft, non-distended", seg, confidence=0.88)
            if any(w in lower for w in ("pedal edema", "swelling in feet", "pairon mein sujan")):
                if _is_negated_around(text, "edema") or _is_negated_around(text, "sujan"):
                    add_entity("examination_finding", "No pedal edema", seg, confidence=0.88)
                else:
                    add_entity("examination_finding", "Pedal edema noted", seg, confidence=0.88)

        # 7. Diagnosis / Clinical Assessment (only if doctor states it)
        if speaker == "doctor":
            for pat, diag_label in DIAGNOSIS_PATTERNS:
                if re.search(pat, lower):
                    is_suspected = any(w in lower for w in ("lag raha", "lagta hai", "possible", "suspected", "likely", "rule out", "could be", "irukkalam"))
                    final_diag = f"Suspected {diag_label}" if is_suspected else diag_label
                    status = "unconfirmed_interpretation" if is_suspected else "explicitly_stated"
                    add_entity("diagnosis", final_diag, seg, status=status, confidence=0.91)

        # 8. Medications: distinguish Medication History (patient taking) vs Prescription (doctor prescribing)
        is_prescribing = speaker == "doctor" and any(
            w in lower
            for w in (
                "prescribe", "likh", "lena", "leni", "le lijiye", "shuru", "start",
                "continue", "badha", "increase", "tablet", "tab ", "capsule", "syrup",
                "edunga", "saapidung", "mg", "dawai",
            )
        )
        is_med_history = (speaker == "patient" or any(w in lower for w in ("le raha", "le rahi", "taking", "chal rahi", "band kar di", "missed", "skip", "eduthuttu"))) and not (
            speaker == "doctor" and any(w in lower for w in ("likh raha", "prescribe", "shuru karte", "start"))
        )

        for pat, med_name in MEDICATION_CATALOG:
            if re.search(pat, lower):
                dose_m = re.search(r"\b(\d+(?:\.\d+)?\s*(?:mg|mcg|ml|g|iu))\b", lower)
                dosage = dose_m.group(1) if dose_m else ("650 mg" if "650" in lower else None)
                freq = _extract_frequency(text)
                dur = _extract_duration(text)
                instructions = None
                if any(w in lower for w in ("khane ke baad", "after food", "after meals", "saapitta piragu")):
                    instructions = "After food"
                elif any(w in lower for w in ("khali pet", "empty stomach", "before breakfast", "before food", "verum vayitril")):
                    instructions = "Before food / empty stomach"

                if is_prescribing:
                    rx_key = (med_name.lower(), seg.get("id"))
                    if rx_key not in seen_rx_keys:
                        seen_rx_keys.add(rx_key)
                        prescriptions.append(
                            ExtractedPrescription(
                                medication_name=med_name,
                                dosage=dosage,
                                route="Oral",
                                frequency=freq,
                                duration=dur,
                                instructions=instructions,
                                segment_id=seg.get("id"),
                                original_text=text,
                            )
                        )
                        parts = [med_name]
                        if dosage:
                            parts.append(dosage)
                        if freq:
                            parts.append(freq)
                        if dur:
                            parts.append(f"for {dur}")
                        if instructions:
                            parts.append(f"({instructions})")
                        add_entity("prescription", " ".join(parts), seg, confidence=0.93)
                elif is_med_history:
                    adherence = ""
                    if any(w in lower for w in ("band kar di", "skip", "missed", "irregular", "nahi li", "stopped", "niruthitten")):
                        adherence = " (irregular adherence / missed doses reported)"
                    add_entity(
                        "medication_history",
                        f"Current/past medication: {med_name}{f' {dosage}' if dosage else ''}{adherence}",
                        seg,
                        confidence=0.89,
                    )

        # 9. Investigations / Treatment Plan
        if speaker == "doctor":
            for pat, inv_label in INVESTIGATION_PATTERNS:
                if re.search(pat, lower) and any(
                    w in lower for w in ("test", "karwa", "karna", "check", "order", "report", "advise", "pannunga", "blood")
                ):
                    add_entity("treatment_plan", f"Investigation advised: {inv_label}", seg, confidence=0.91)

            # Lifestyle / Dietary advice
            if any(w in lower for w in ("namak kam", "low salt", "salt intake", "salt kam")):
                add_entity("treatment_plan", "Dietary advice: Reduce salt intake", seg, confidence=0.90)
            if any(w in lower for w in ("paani zyada", "plenty of fluids", "hydrated", "warm water", "garam paani", "hydration", "thanni")):
                add_entity("treatment_plan", "Supportive care: Maintain hydration / warm fluids", seg, confidence=0.89)
            if any(w in lower for w in ("spicy", "oily", "tala bhuna", "masaledar", "bahar ka khana")):
                add_entity("treatment_plan", "Dietary advice: Avoid spicy, oily, and outside food", seg, confidence=0.90)
            if any(w in lower for w in ("walk", "exercise", "diet control", "meetha kam", "sugar kam", "sweets")):
                add_entity("treatment_plan", "Lifestyle advice: Diet control and regular physical activity", seg, confidence=0.89)
            if any(w in lower for w in ("rest", "aaram", "aram")):
                add_entity("treatment_plan", "Advice: Adequate rest", seg, confidence=0.88)

            # 10. Follow-up Instructions
            if any(w in lower for w in ("follow up", "follow-up", "dobara", "wapas", "review", "milna", "phir aana", "vaanga", "emergency", "red flag")):
                dur = _extract_duration(text)
                if dur:
                    add_entity("follow_up", f"Follow-up in {dur} (or earlier if symptoms worsen)", seg, confidence=0.92)
                else:
                    add_entity("follow_up", f"Follow-up advised: {text}", seg, confidence=0.86)

    return ClinicalExtractionBundle(
        entities=entities,
        prescriptions=prescriptions,
        provider="local_nlp",
        warnings=warnings,
    )
