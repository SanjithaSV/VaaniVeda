from typing import Dict, List

from app.models.clinical import Consultation
from app.schemas.clinical import PatientSummaryOut


DISCLAIMERS = {
    "english": (
        "Patient-Friendly Summary (Not a substitute for the signed medical prescription). "
        "This summary reflects only what your doctor recorded during your consultation. "
        "Please follow your doctor's signed prescription and seek urgent care if symptoms worsen."
    ),
    "hindi": (
        "रोगी के लिए सरल सारांश (यह डॉक्टर के हस्ताक्षरित पर्चे का विकल्प नहीं है)। "
        "यह सारांश केवल वही जानकारी दिखाता है जो डॉक्टर ने आपकी जांच में दर्ज की है। "
        "कृपया डॉक्टर के पर्चे के अनुसार ही दवा लें और तकलीफ बढ़ने पर तुरंत अस्पताल जाएं।"
    ),
    "tamil_english": (
        "Patient-Friendly Summary / நோயாளிக்கான எளிய சுருக்கம் (Doctor-in signed prescription-க்கு மாற்று அல்ல). "
        "Indha summary doctor ungal consultation-il record seidha details mattume kaattum. "
        "Doctor sonna prescription padi marundhu edungal; symptoms adhigamaanaal udane doctor-ai paarkavum."
    ),
}

TITLES = {
    "english": "Your Consultation Summary",
    "hindi": "आपकी ओपीडी जांच का सरल सारांश",
    "tamil_english": "Ungal OPD Consultation Summary (Tamil-English)",
}


def _simplify_for_language(text: str, language: str) -> str:
    if language == "english":
        return text
    if language == "hindi":
        replacements = {
            "Twice daily (BD)": "दिन में दो बार (सुबह और शाम)",
            "Three times daily (TDS)": "दिन में तीन बार (सुबह, दोपहर और रात)",
            "Once daily (OD)": "दिन में एक बार",
            "As needed (SOS)": "ज़रूरत पड़ने पर",
            "After food": "खाना खाने के बाद",
            "Before food / empty stomach": "खाली पेट / खाने से पहले",
            "Follow-up in": "दोबारा दिखाने का समय:",
            "Investigation advised:": "डॉक्टर द्वारा बताई गई जांच:",
            "Dietary advice:": "खान-पान की सलाह:",
            "Lifestyle advice:": "जीवनशैली की सलाह:",
            "Supportive care:": "देखभाल की सलाह:",
            "Advice:": "सलाह:",
        }
        out = text
        for k, v in replacements.items():
            out = out.replace(k, v)
        return out
    # tamil_english
    replacements = {
        "Twice daily (BD)": "Dinamum 2 murai (Morning & Night)",
        "Three times daily (TDS)": "Dinamum 3 murai (Morning, Afternoon & Night)",
        "Once daily (OD)": "Dinamum 1 murai",
        "As needed (SOS)": "Thevai irundhaal mattum (SOS)",
        "After food": "Saapitta piragu (After food)",
        "Before food / empty stomach": "Saapiduvadharku munbu (Empty stomach)",
        "Follow-up in": "Meendum paarkka vendiya naal:",
        "Investigation advised:": "Doctor sonna test:",
        "Dietary advice:": "Unavu murai advice:",
    }
    out = text
    for k, v in replacements.items():
        out = out.replace(k, v)
    return out


def build_patient_summary(consultation: Consultation, language: str = "hindi") -> PatientSummaryOut:
    """
    Generates a patient-friendly summary strictly from documented, non-removed,
    and verified/supported SOAP statements and prescriptions.
    NEVER adds medical advice absent from the clinical plan.
    """
    lang = language if language in DISCLAIMERS else "english"
    soap = consultation.soap_note
    what_recorded: List[str] = []
    tests: List[str] = []
    follow_up: List[str] = []
    advice: List[str] = []
    medicines: List[Dict[str, str]] = []

    if soap:
        for stmt in soap.statements:
            if stmt.is_removed or stmt.is_missing_placeholder:
                continue
            # Clinical safety: exclude UNSUPPORTED or CONTRADICTED items unless explicitly doctor-verified
            ver_status = stmt.verification.status if stmt.verification else "SUPPORTED"
            if ver_status in ("UNSUPPORTED", "CONTRADICTED") and not stmt.doctor_verified:
                continue

            if stmt.section in ("S", "O", "A"):
                what_recorded.append(_simplify_for_language(stmt.text, lang))
            elif stmt.section == "P":
                sub_lower = stmt.subsection.lower()
                if "investigation" in sub_lower:
                    tests.append(_simplify_for_language(stmt.text, lang))
                elif "follow" in sub_lower:
                    follow_up.append(_simplify_for_language(stmt.text, lang))
                elif "prescription" not in sub_lower:
                    advice.append(_simplify_for_language(stmt.text, lang))

    for rx in consultation.prescriptions:
        if rx.verification_status in ("UNSUPPORTED", "CONTRADICTED"):
            continue
        how_when = " ".join(
            p
            for p in [
                _simplify_for_language(rx.frequency or "", lang),
                f"for {rx.duration}" if rx.duration else "",
                f"({_simplify_for_language(rx.instructions, lang)})" if rx.instructions else "",
            ]
            if p
        ).strip()
        medicines.append(
            {
                "name": rx.medication_name,
                "dosage": rx.dosage or "As directed on prescription",
                "schedule": how_when or "As directed by doctor",
            }
        )

    lines = [
        TITLES[lang],
        "=" * len(TITLES[lang]),
        f"Status: {'Doctor-Approved Plan' if (soap and soap.is_approved) else 'Draft (Awaiting Doctor Approval)'}",
        "",
    ]
    if what_recorded:
        lines.append("Recorded Clinical Summary:")
        lines.extend(f"- {item}" for item in what_recorded)
        lines.append("")
    if medicines:
        lines.append("Prescribed Medicines:")
        for m in medicines:
            lines.append(f"- {m['name']} ({m['dosage']}): {m['schedule']}")
        lines.append("")
    if tests:
        lines.append("Recommended Tests:")
        lines.extend(f"- {t}" for t in tests)
        lines.append("")
    if advice:
        lines.append("Doctor's Advice:")
        lines.extend(f"- {a}" for a in advice)
        lines.append("")
    if follow_up:
        lines.append("Follow-Up:")
        lines.extend(f"- {f}" for f in follow_up)
        lines.append("")
    lines.append(DISCLAIMERS[lang])

    return PatientSummaryOut(
        consultation_id=consultation.id,
        language=lang,
        is_approved_note=bool(soap and soap.is_approved),
        disclaimer=DISCLAIMERS[lang],
        title=TITLES[lang],
        what_doctor_recorded=what_recorded,
        medicines_prescribed=medicines,
        tests_recommended=tests,
        follow_up_instructions=follow_up,
        advice=advice,
        plain_text="\n".join(lines),
    )
