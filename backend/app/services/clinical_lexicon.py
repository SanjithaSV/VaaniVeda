"""
Shared Hinglish, Tamil-English (Tanglish), and English clinical lexicon for:
1. Deterministic clinical information extraction (offline / local_nlp mode)
2. Independent statement-to-transcript evidence linking
3. Unsupported & Contradicted finding verification
"""

from typing import Dict, List, Tuple

# Canonical clinical concept -> list of Hinglish / Tamil-English / English synonyms/phrases
CONCEPT_SYNONYMS: Dict[str, List[str]] = {
    "fever": [
        "fever", "bukhar", "bukhaar", "taap", "temp", "temperature", "pyrexia",
        "kaichal", "kachaal", "body hot", "garam", "chills", "thandi lag",
    ],
    "cough": [
        "cough", "khansi", "khaansi", "khasi", "irumal", "sputum", "balgam", "phlegm", "dry cough", "sukhi khansi",
    ],
    "cold": [
        "cold", "zukam", "zukaam", "sardi", "runny nose", "naak beh", "nasal congestion", "sali",
    ],
    "sore throat": [
        "sore throat", "gale mein dard", "gala kharab", "throat pain", "thondai vali", "gale mein kharash",
    ],
    "headache": [
        "headache", "sir dard", "sar dard", "sir mein dard", "migraine", "thalai vali", "head pain",
    ],
    "dizziness": [
        "dizziness", "dizzy", "chakkar", "vertigo", "lightheaded", "giddiness", "mayakkam", "sir ghum",
    ],
    "abdominal pain": [
        "abdominal pain", "pet dard", "pet mein dard", "stomach pain", "stomach ache",
        "epigastric pain", "acidity", "gas", "jalan", "heartburn", "vayiru vali", "upper abdomen",
    ],
    "nausea": [
        "nausea", "ji machal", "ulti jaisa", "vomiting", "ulti", "vomit", "vaanthi",
    ],
    "diarrhea": [
        "diarrhea", "loose motion", "loose motions", "dast", "patle dast", "vayasu pokku",
    ],
    "chest pain": [
        "chest pain", "seene mein dard", "chhati mein dard", "nenju vali",
    ],
    "shortness of breath": [
        "shortness of breath", "breathlessness", "saans phool", "saans lene mein dikkat", "dyspnea", "moochu thinaral",
    ],
    "fatigue": [
        "fatigue", "weakness", "kamzori", "thakan", "tired", "tiredness", "sornthu",
    ],
    "body ache": [
        "body ache", "badan dard", "haath pair dard", "myalgia", "udal vali", "joint pain",
    ],
    "diabetes": [
        "diabetes", "sugar", "diabetic", "type 2 diabetes", "t2dm", "dm", "madhumeh", "sarkarai",
        "fasting sugar", "fbs", "ppbs", "hba1c", "blood sugar", "glucose",
    ],
    "hypertension": [
        "hypertension", "htn", "high bp", "bp high", "blood pressure", "bp", "pressure",
    ],
    "asthma": [
        "asthma", "dama", "wheezing", "inhaler",
    ],
    "allergy": [
        "allergy", "allergies", "allergic", "drug allergy", "drug allergies", "penicillin", "sulfa", "rash", "reaction", "elergy",
    ],
    "blood pressure": [
        "bp", "blood pressure", "mmhg", "systolic", "diastolic", "140/", "150/", "130/", "120/", "160/",
    ],
    "pulse": [
        "pulse", "heart rate", "hr", "bpm", "nabz", "per minute",
    ],
    "spo2": [
        "spo2", "oxygen", "saturation", "o2",
    ],
    "temperature": [
        "temperature", "temp", "100", "101", "102", "103", "99", "98.6", "fahrenheit", "degree",
    ],
    "weight": [
        "weight", "wazan", "kg", "kilo",
    ],
    "paracetamol": ["paracetamol", "dolo", "dolo 650", "crocin", "calpol", "pcm"],
    "azithromycin": ["azithromycin", "azithral", "azee"],
    "cetirizine": ["cetirizine", "okacet", "cetzine", "levocetirizine"],
    "pantoprazole": ["pantoprazole", "pan 40", "pan-40", "pan d", "pantocid", "omeprazole"],
    "ondansetron": ["ondansetron", "emeset", "vomikind"],
    "metformin": ["metformin", "glycomet", "glucophage"],
    "glimepiride": ["glimepiride", "amaryl", "glimy"],
    "amlodipine": ["amlodipine", "amlodac", "amlong", "stamlo"],
    "telmisartan": ["telmisartan", "telma", "telmikind"],
    "betahistine": ["betahistine", "vertin"],
    "drotaverine": ["drotaverine", "drotin"],
    "ors": ["ors", "electral", "oral rehydration"],
    "cough syrup": ["cough syrup", "syrup", "benadryl", "grilinctus", "ascoril", "ambroxol", "dextromethorphan"],
    "cbc": ["cbc", "complete blood count", "blood test"],
    "hba1c": ["hba1c", "a1c", "three month sugar", "3 month sugar"],
    "fbs": ["fbs", "fasting blood sugar", "fasting sugar", "khali pet sugar"],
    "ppbs": ["ppbs", "post prandial", "khane ke baad sugar"],
    "ecg": ["ecg", "ekg"],
    "ultrasound": ["ultrasound", "usg", "sonography"],
    "lipid profile": ["lipid profile", "cholesterol"],
    "kft": ["kft", "kidney function", "creatinine", "renal function"],
    "lft": ["lft", "liver function"],
    "viral fever": ["viral fever", "viral", "viral infection", "viral uri", "upper respiratory"],
    "gastritis": ["gastritis", "acid peptic", "acidity", "gerd"],
    "migraine": ["migraine", "tension headache"],
    "follow up": ["follow up", "follow-up", "dobara", "phir aana", "milna", "review", "wapas aana", "vaanga", "revisit"],
    "hydration": ["hydration", "hydrated", "fluids", "warm water", "garam paani", "paani zyada", "plenty of fluids", "thanni"],
    "rest": ["rest", "aaram", "aram"],
    "salt": ["salt", "namak", "low salt"],
    "spicy food": ["spicy", "oily", "tala bhuna", "masaledar", "bahar ka khana"],
    "diet exercise": ["walk", "exercise", "diet", "meetha", "sweets", "physical activity"],
    "chest exam": ["chest clear", "lungs clear", "auscultation", "breath sounds", "bilateral air entry"],
    "throat exam": ["throat congested", "pharynx congested", "congested pharynx", "tonsils", "gala laal"],
    "abdomen exam": ["epigastric tenderness", "abdomen soft", "tenderness", "pet soft"],
    "pedal edema": ["pedal edema", "swelling in feet", "pairon mein sujan", "sujan"],
    "tingling": ["tingling", "numbness", "pairon mein jhunjhuni", "jhunjhuni"],
    "polyuria": ["frequent urination", "baar baar peshab", "polyuria", "excessive thirst", "zyada pyaas"],
}

# Hindi / Hinglish / Tamil number words -> digits
HINDI_NUMBERS: Dict[str, str] = {
    "ek": "1", "one": "1", "onnu": "1",
    "do": "2", "two": "2", "rendu": "2",
    "teen": "3", "three": "3", "moonu": "3",
    "chaar": "4", "char": "4", "four": "4", "naalu": "4",
    "paanch": "5", "panch": "5", "five": "5", "anju": "5",
    "chhe": "6", "che": "6", "six": "6", "aaru": "6",
    "saat": "7", "sat": "7", "seven": "7", "ezhu": "7",
    "aath": "8", "eight": "8",
    "nau": "9", "nine": "9",
    "das": "10", "ten": "10", "pathu": "10",
    "pandrah": "15", "fifteen": "15",
    "bees": "20", "twenty": "20",
    "tees": "30", "thirty": "30",
    "kal": "yesterday", "netru": "yesterday",
    "aaj": "today", "inniku": "today",
    "hafte": "week", "hafta": "week", "week": "week", "vaaram": "week",
    "mahine": "month", "mahina": "month", "month": "month", "maasam": "month",
    "saal": "year", "year": "year", "varusham": "year",
    "din": "days", "day": "day", "days": "days", "naal": "days",
}

FREQUENCY_PATTERNS: List[Tuple[str, str]] = [
    (r"\b(subah[\s\-]+shaam|morning\s+and\s+night|twice\s+daily|twice\s+a\s+day|din\s+mein\s+do\s+baar|2\s+times|bd|b\.d\.)\b", "Twice daily (BD)"),
    (r"\b(subah[\s\-]+dopahar[\s\-]+raat|three\s+times|thrice\s+daily|din\s+mein\s+teen\s+baar|3\s+times|tds|t\.d\.s\.)\b", "Three times daily (TDS)"),
    (r"\b(once\s+daily|once\s+a\s+day|din\s+mein\s+ek\s+baar|ek\s+baar|subah\s+ek|raat\s+ko\s+ek|od|o\.d\.|hs|at\s+night|raat\s+ko)\b", "Once daily (OD)"),
    (r"\b(sos|as\s+needed|zaroorat\s+padne\s+par|jab\s+bukhar\s+ho|jab\s+dard\s+ho|if\s+needed)\b", "As needed (SOS)"),
]

NEGATION_CUES = [
    " nahi ", " nahin ", " nhi ", " na ", " no ", " not ", " never ", " denies ", " denied ",
    " without ", " absent ", " nil ", " none ", " illa ", " illai ", " vendam ", " kidayathu ",
    "koi allergy nahi", "no known", "kabhi nahi", "band kar di", "missed", "skip",
]

NORMAL_CLAIM_CUES = [
    "is normal", "are normal", "within normal limits", "wnl", "normal range",
    "unremarkable", "clear to auscultation", "no abnormality detected", "nad",
]
