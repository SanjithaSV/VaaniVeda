"""
Synthetic Hinglish & Tamil-English OPD Consultation Dataset for VaaniVeda.
All patient names and encounters are 100% synthetic (no real patient data).

Includes 6 scenarios:
1. fever_cough       — Hinglish: Fever & cough (missing BP, includes demo injected unsupported claim option)
2. headache_dizziness — Hinglish: Headache & dizziness with BP reading and vertigo
3. diabetes_followup — Hinglish: Type 2 Diabetes follow-up with FBS/HbA1c, irregular medication adherence (contradiction test)
4. abdominal_pain    — Hinglish: Epigastric abdominal pain & acidity, missing allergy discussion
5. hypertension_followup — Hinglish: Uncontrolled HTN follow-up with BP 154/96, pedal edema denied, adherence gap
6. tamil_english_uri — Tamil-English (Tanglish): Fever, cough, sore throat consultation
"""

import math
import struct
import wave
from pathlib import Path
from typing import Any, Dict, List


SYNTHETIC_CONSULTATIONS: List[Dict[str, Any]] = [
    {
        "key": "fever_cough",
        "title": "Fever & Dry Cough — Acute OPD Visit",
        "language_mode": "hinglish",
        "patient": {
            "name": "Rohan Verma (Demo)",
            "mrn": "DEMO-OPD-1001",
            "age": 32,
            "gender": "male",
            "preferred_language": "hindi",
        },
        "doctor": {
            "name": "Dr. Ananya Sharma",
            "specialty": "General Medicine (OPD)",
            "registration_number": "MCI-DEMO-48210",
            "hospital_name": "VaaniVeda Demo OPD Clinic",
        },
        "segments": [
            {"speaker": "Doctor", "start_time": 0.0, "end_time": 5.2, "text": "Namaste Rohan ji, bataiye kya takleef ho rahi hai aaj?", "confidence": 0.96},
            {"speaker": "Patient", "start_time": 5.5, "end_time": 13.8, "text": "Doctor saab, mujhe teen din se bukhar hai aur kal se sukhi khansi bhi shuru hui hai.", "confidence": 0.95},
            {"speaker": "Patient", "start_time": 14.2, "end_time": 21.0, "text": "Gale mein dard bhi lag raha hai aur shaam ko thoda badan dard hota hai. Ulti ya loose motion nahi hai.", "confidence": 0.93},
            {"speaker": "Doctor", "start_time": 21.5, "end_time": 28.4, "text": "Kisi dawai se koi allergy hai aapko? Aur pehle se diabetes ya asthma jaisi koi bimari?", "confidence": 0.97},
            {"speaker": "Patient", "start_time": 28.9, "end_time": 34.5, "text": "Nahi doctor, koi allergy nahi hai aur koi purani bimari bhi nahi hai.", "confidence": 0.95},
            {"speaker": "Doctor", "start_time": 35.0, "end_time": 44.8, "text": "Theek hai, temperature 101.2 degree Fahrenheit hai aur SpO2 98% hai. Chest auscultation par chest clear hai, throat congested dikh raha hai.", "confidence": 0.96},
            {"speaker": "Doctor", "start_time": 45.2, "end_time": 54.5, "text": "Yeh viral fever lag raha hai. Main Dolo 650 mg tablet subah shaam khane ke baad teen din ke liye likh rahi hoon.", "confidence": 0.96},
            {"speaker": "Doctor", "start_time": 55.0, "end_time": 64.2, "text": "Saath mein Cetirizine 10 mg raat ko paanch din ke liye le lijiye. Garam paani aur plenty of fluids pijiye aur aaram kijiye.", "confidence": 0.94},
            {"speaker": "Doctor", "start_time": 64.6, "end_time": 73.0, "text": "Agar teen din mein bukhar kam na ho toh CBC test karwa kar follow-up ke liye 3 days mein dobara milna.", "confidence": 0.95},
        ],
        # Optional hallucination audit statements to demonstrate Unsupported Finding Detection in Demo Mode
        "demo_audit_challenges": [
            {
                "section": "O",
                "subsection": "Vital Signs",
                "text": "Blood pressure is normal at 120/80 mmHg.",
            },
            {
                "section": "S",
                "subsection": "Past Medical History",
                "text": "Patient has Type 2 Diabetes.",
            },
        ],
        "expected_entities": ["fever", "cough", "sore throat", "101.2", "98%", "viral fever", "paracetamol", "cetirizine", "cbc"],
        "expected_unsupported": ["Blood pressure is normal at 120/80 mmHg.", "Patient has Type 2 Diabetes."],
    },
    {
        "key": "headache_dizziness",
        "title": "Headache & Dizziness — OPD Evaluation",
        "language_mode": "hinglish",
        "patient": {
            "name": "Meera Nair (Demo)",
            "mrn": "DEMO-OPD-1002",
            "age": 41,
            "gender": "female",
            "preferred_language": "english",
        },
        "doctor": {
            "name": "Dr. Ananya Sharma",
            "specialty": "General Medicine (OPD)",
            "registration_number": "MCI-DEMO-48210",
            "hospital_name": "VaaniVeda Demo OPD Clinic",
        },
        "segments": [
            {"speaker": "Doctor", "start_time": 0.0, "end_time": 4.8, "text": "Bataiye Meera ji, kya problem ho rahi hai?", "confidence": 0.97},
            {"speaker": "Patient", "start_time": 5.2, "end_time": 14.0, "text": "Doctor, pichle char din se tez sir dard hai aur subah uthne par chakkar aate hain.", "confidence": 0.94},
            {"speaker": "Patient", "start_time": 14.5, "end_time": 21.5, "text": "Thoda nausea lagta hai par ulti nahi hui. Bukhar ya chest pain nahi hai.", "confidence": 0.93},
            {"speaker": "Doctor", "start_time": 22.0, "end_time": 29.0, "text": "Aapka BP check kiya, BP 126/82 mmHg hai aur pulse 78 bpm hai.", "confidence": 0.96},
            {"speaker": "Patient", "start_time": 29.5, "end_time": 35.8, "text": "Meri mummy ko migraine ki problem thi, par mujhe kisi dawai se koi allergy nahi hai.", "confidence": 0.94},
            {"speaker": "Doctor", "start_time": 36.2, "end_time": 46.0, "text": "Symptoms dekh kar peripheral vertigo aur tension headache lag raha hai. Main Betahistine 16 mg subah shaam paanch din ke liye prescribe kar rahi hoon.", "confidence": 0.95},
            {"speaker": "Doctor", "start_time": 46.5, "end_time": 55.5, "text": "Sir dard ke liye Paracetamol 500 mg SOS jab dard ho tab khane ke baad le sakti hain. Paani zyada pijiye aur aaram kijiye.", "confidence": 0.95},
            {"speaker": "Doctor", "start_time": 56.0, "end_time": 63.0, "text": "5 days mein follow-up ke liye wapas aana, agar chakkar badhe toh turant dikhaiye.", "confidence": 0.96},
        ],
        "demo_audit_challenges": [],
        "expected_entities": ["headache", "dizziness", "126/82", "78", "betahistine", "paracetamol", "vertigo"],
        "expected_unsupported": [],
    },
    {
        "key": "diabetes_followup",
        "title": "Type 2 Diabetes Follow-up & Adherence Review",
        "language_mode": "hinglish",
        "patient": {
            "name": "Suresh Kulkarni (Demo)",
            "mrn": "DEMO-OPD-1003",
            "age": 56,
            "gender": "male",
            "preferred_language": "hindi",
        },
        "doctor": {
            "name": "Dr. Rajesh Menon",
            "specialty": "Internal Medicine",
            "registration_number": "MCI-DEMO-33109",
            "hospital_name": "VaaniVeda Demo OPD Clinic",
        },
        "segments": [
            {"speaker": "Doctor", "start_time": 0.0, "end_time": 5.5, "text": "Suresh ji, sugar follow-up ke liye aaye hain. Reports dikhaiye aur dawai kaise chal rahi hai?", "confidence": 0.96},
            {"speaker": "Patient", "start_time": 6.0, "end_time": 16.0, "text": "Doctor saab, mujhe paanch saal se diabetes hai. Sach kahoon toh pichle do hafte se maine Metformin 500 mg ki raat wali goli skip kar di thi.", "confidence": 0.94},
            {"speaker": "Patient", "start_time": 16.5, "end_time": 24.5, "text": "Abhi baar baar peshab aata hai aur pairon mein jhunjhuni bhi mehsoos ho rahi hai. Koi drug allergy nahi hai.", "confidence": 0.93},
            {"speaker": "Doctor", "start_time": 25.0, "end_time": 34.5, "text": "Aapki report mein Fasting Blood Sugar 186 mg/dL hai, PPBS 248 mg/dL aur HbA1c 8.1% aaya hai. BP 134/84 mmHg hai.", "confidence": 0.97},
            {"speaker": "Doctor", "start_time": 35.0, "end_time": 44.5, "text": "Yeh uncontrolled diabetes hai. Metformin 500 mg subah shaam khane ke baad 30 days ke liye regular continue kijiye.", "confidence": 0.96},
            {"speaker": "Doctor", "start_time": 45.0, "end_time": 54.0, "text": "Saath mein Glimepiride 1 mg subah khali pet 30 days ke liye shuru karte hain. Meetha kam kijiye aur daily walk kijiye.", "confidence": 0.95},
            {"speaker": "Doctor", "start_time": 54.5, "end_time": 63.0, "text": "KFT aur Lipid Profile test karwa lijiye aur 4 weeks mein follow-up ke liye milna.", "confidence": 0.95},
        ],
        "demo_audit_challenges": [
            {
                "section": "S",
                "subsection": "Medication History",
                "text": "Patient is taking Metformin regularly with no missed doses.",
            }
        ],
        "expected_entities": ["diabetes", "metformin", "186", "248", "8.1", "glimepiride", "kft", "lipid profile"],
        "expected_unsupported": [],
    },
    {
        "key": "abdominal_pain",
        "title": "Epigastric Abdominal Pain & Acidity",
        "language_mode": "hinglish",
        "patient": {
            "name": "Priya Deshmukh (Demo)",
            "mrn": "DEMO-OPD-1004",
            "age": 29,
            "gender": "female",
            "preferred_language": "hindi",
        },
        "doctor": {
            "name": "Dr. Ananya Sharma",
            "specialty": "General Medicine (OPD)",
            "registration_number": "MCI-DEMO-48210",
            "hospital_name": "VaaniVeda Demo OPD Clinic",
        },
        "segments": [
            {"speaker": "Doctor", "start_time": 0.0, "end_time": 4.5, "text": "Priya ji, kya takleef hai bataiye?", "confidence": 0.97},
            {"speaker": "Patient", "start_time": 5.0, "end_time": 14.5, "text": "Doctor, do din se upar pet mein dard aur bahut acidity aur jalan ho rahi hai. Kal raat ek baar ulti bhi hui thi.", "confidence": 0.94},
            {"speaker": "Patient", "start_time": 15.0, "end_time": 21.0, "text": "Loose motion ya bukhar nahi hai. Bahar ka spicy khana khaya tha do din pehle.", "confidence": 0.95},
            {"speaker": "Doctor", "start_time": 21.5, "end_time": 30.0, "text": "On examination, abdomen soft hai par mild epigastric tenderness hai. Pulse 84 bpm hai.", "confidence": 0.96},
            {"speaker": "Doctor", "start_time": 30.5, "end_time": 40.5, "text": "Yeh acute gastritis lag raha hai. Main Pantoprazole 40 mg subah khali pet 7 days ke liye likh rahi hoon.", "confidence": 0.96},
            {"speaker": "Doctor", "start_time": 41.0, "end_time": 50.0, "text": "Ulti ke liye Ondansetron 4 mg SOS zaroorat padne par le lijiye. Spicy aur oily bahar ka khana band rakhiye.", "confidence": 0.95},
            {"speaker": "Doctor", "start_time": 50.5, "end_time": 58.0, "text": "Agar 5 days mein aaram na mile toh USG abdomen ultrasound karwana hoga. 5 days mein follow-up aana.", "confidence": 0.95},
        ],
        "demo_audit_challenges": [],
        "expected_entities": ["abdominal pain", "acidity", "vomiting", "epigastric tenderness", "gastritis", "pantoprazole", "ondansetron", "ultrasound"],
        "expected_unsupported": [],
    },
    {
        "key": "hypertension_followup",
        "title": "Hypertension Follow-up — Elevated BP Review",
        "language_mode": "hinglish",
        "patient": {
            "name": "Harish Patel (Demo)",
            "mrn": "DEMO-OPD-1005",
            "age": 61,
            "gender": "male",
            "preferred_language": "hindi",
        },
        "doctor": {
            "name": "Dr. Rajesh Menon",
            "specialty": "Internal Medicine",
            "registration_number": "MCI-DEMO-33109",
            "hospital_name": "VaaniVeda Demo OPD Clinic",
        },
        "segments": [
            {"speaker": "Doctor", "start_time": 0.0, "end_time": 5.0, "text": "Harish ji, BP check-up ke liye aaye hain. Koi sir dard ya saans phoolne ki shikayat?", "confidence": 0.96},
            {"speaker": "Patient", "start_time": 5.5, "end_time": 15.0, "text": "Doctor, halka sir dard rehta hai subah, par chest pain ya saans phoolna nahi hai. Mujhe aath saal se high BP hai.", "confidence": 0.94},
            {"speaker": "Patient", "start_time": 15.5, "end_time": 23.0, "text": "Main Amlodipine 5 mg le raha tha par pichle ek hafte se dawai khatam ho gayi thi toh band kar di.", "confidence": 0.93},
            {"speaker": "Doctor", "start_time": 23.5, "end_time": 32.5, "text": "Aapka BP aaj 154/96 mmHg hai, pulse 82 bpm hai. Pairon mein sujan nahi hai, no pedal edema.", "confidence": 0.97},
            {"speaker": "Doctor", "start_time": 33.0, "end_time": 43.0, "text": "Yeh uncontrolled hypertension hai. Amlodipine 5 mg subah ek baar aur Telmisartan 40 mg subah ek baar 30 days ke liye shuru kijiye.", "confidence": 0.96},
            {"speaker": "Doctor", "start_time": 43.5, "end_time": 53.0, "text": "Khane mein namak kam kijiye. ECG aur KFT blood test karwa lijiye aur 2 weeks mein BP review ke liye follow-up aana.", "confidence": 0.95},
        ],
        "demo_audit_challenges": [
            {
                "section": "O",
                "subsection": "Vital Signs",
                "text": "Blood pressure is normal.",
            }
        ],
        "expected_entities": ["hypertension", "154/96", "82", "amlodipine", "telmisartan", "ecg", "kft"],
        "expected_unsupported": [],
    },
    {
        "key": "tamil_english_uri",
        "title": "Tamil-English OPD — Fever & Sore Throat",
        "language_mode": "tamil_english",
        "patient": {
            "name": "Karthik Subramanian (Demo)",
            "mrn": "DEMO-OPD-1006",
            "age": 35,
            "gender": "male",
            "preferred_language": "tamil_english",
        },
        "doctor": {
            "name": "Dr. Kavitha Sundaram",
            "specialty": "General Medicine (OPD)",
            "registration_number": "TNMC-DEMO-77412",
            "hospital_name": "VaaniVeda Demo OPD Clinic",
        },
        "segments": [
            {"speaker": "Doctor", "start_time": 0.0, "end_time": 4.8, "text": "Vanakkam Karthik, enna problem? Solunga.", "confidence": 0.96},
            {"speaker": "Patient", "start_time": 5.2, "end_time": 14.0, "text": "Doctor, moonu naal-aa kaichal irukku, netru irundhu irumal aur thondai vali aarambichiduchu.", "confidence": 0.93},
            {"speaker": "Patient", "start_time": 14.5, "end_time": 20.5, "text": "Vaanthi illai, allergy edhuvum illai doctor.", "confidence": 0.94},
            {"speaker": "Doctor", "start_time": 21.0, "end_time": 30.0, "text": "Temperature 100.8 degree Fahrenheit, SpO2 99% irukku. Chest clear, throat congested.", "confidence": 0.96},
            {"speaker": "Doctor", "start_time": 30.5, "end_time": 41.0, "text": "Idhu viral fever irukkalam. Paracetamol 650 mg tablet morning and night saapitta piragu 3 days edunga.", "confidence": 0.95},
            {"speaker": "Doctor", "start_time": 41.5, "end_time": 50.0, "text": "Cetirizine 10 mg night 5 days edunga. Warm water nalla kudinga, 3 days-la follow-up vaanga.", "confidence": 0.95},
        ],
        "demo_audit_challenges": [],
        "expected_entities": ["fever", "cough", "sore throat", "100.8", "99%", "viral fever", "paracetamol", "cetirizine"],
        "expected_unsupported": [],
    },
]


def get_scenario_by_key(key: str) -> Dict[str, Any] | None:
    for item in SYNTHETIC_CONSULTATIONS:
        if item["key"] == key:
            return item
    return None


def generate_synthetic_demo_wav(dest_path: Path, duration_seconds: float = 8.0) -> float:
    """
    Generates a clean, gentle multi-tone synthetic placeholder WAV file so the
    browser audio player and timestamp scrubbing work smoothly in Demo Mode.
    """
    sample_rate = 16000
    n_samples = int(sample_rate * min(duration_seconds, 12.0))
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dest_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_samples):
            t = i / sample_rate
            # Soft ambient chime pulse every 2 seconds to represent speech segments
            env = 0.08 * math.exp(-((t % 2.0) * 3.0))
            val = int(32767 * env * math.sin(2.0 * math.pi * 440.0 * t))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return round(n_samples / float(sample_rate), 2)
