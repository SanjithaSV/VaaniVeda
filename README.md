# VaaniVeda — Ambient Clinical Scribe for Hinglish OPD Consultations

**VaaniVeda** is an end-to-end, evidence-linked ambient clinical documentation web application designed for Indian Outpatient Departments (OPDs), where doctors attend 60–100 patients daily and converse in code-mixed **Hinglish** (Hindi-English) and regional languages such as **Tamil-English (Tanglish)**.

> **Clinical Safety Notice:** VaaniVeda is an AI-assisted clinical documentation scribe — **not** an autonomous diagnostic or prescribing system. Every generated SOAP note, extracted entity, and patient summary requires review, verification, and explicit approval by a qualified doctor.

---

## 1. Architecture

VaaniVeda is built as a **modular monolithic web application** so individual AI/ML components (Speech-to-Text, LLM extractor) can be swapped via environment variables without changing application logic:

```
VaaniVeda/
├── backend/
│   ├── app/
│   │   ├── main.py                      # FastAPI app, CORS, lifecycle
│   │   ├── config.py                    # Env-based Pydantic settings
│   │   ├── database.py                  # SQLAlchemy (SQLite default, PostgreSQL-ready)
│   │   ├── models/clinical.py           # 12 relational models (Patient, Doctor, Consultation, Audio, Transcript, Segments, Entities, SOAP, Statements, Evidence, Verification, Prescriptions)
│   │   ├── schemas/clinical.py          # Strict Pydantic v2 schemas
│   │   ├── services/
│   │   │   ├── audio_service.py         # Audio validation (WAV/MP3/M4A/WEBM/OGG/FLAC), private UUID storage, duration extraction
│   │   │   ├── stt_service.py           # Modular ASR abstraction (faster-whisper, OpenAI Whisper API, IndicWhisper/HF)
│   │   │   ├── llm_provider.py          # Configurable LLM abstraction (OpenAI, Gemini, Ollama, deterministic local_nlp)
│   │   │   ├── clinical_lexicon.py      # Shared Hinglish + Tamil-English + English clinical ontology
│   │   │   ├── clinical_extractor.py    # 12-category structured clinical extraction
│   │   │   ├── soap_generator.py        # Evidence-grounded SOAP generator (marks missing items "Not recorded", never infers normals)
│   │   │   ├── evidence_engine.py       # Independent statement-to-transcript evidence linker (does NOT trust LLM citations)
│   │   │   ├── verifier.py              # Independent SUPPORTED / PARTIALLY_SUPPORTED / UNSUPPORTED / CONTRADICTED detector
│   │   │   ├── patient_summary.py       # Patient-friendly summary (Hindi, English, Tamil-English) strictly from documented plan
│   │   │   ├── fhir_exporter.py         # HL7 FHIR R4 Bundle exporter (Patient, Practitioner, Encounter, Composition, Condition, Observation, MedicationRequest, ServiceRequest)
│   │   │   └── pipeline_service.py      # End-to-end extraction -> SOAP -> evidence -> verification orchestrator
│   │   ├── data/synthetic_dataset.py    # 6 synthetic OPD scenarios (5 Hinglish + 1 Tamil-English) + WAV generator
│   │   └── api/                         # REST API routers (consultations, dashboard, demo, system)
│   ├── evaluation/evaluate_pipeline.py  # Reproducible evaluation framework (WER, Entity Recall, Evidence Attribution, Flag Precision/Recall/F1, SOAP Completeness)
│   ├── tests/                           # Pytest automated test suite
│   ├── init_db.py                       # Database initialization & optional synthetic demo seeder
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── pages/                       # OPD Dashboard, New Consultation, Split-Screen Doctor Review, System & Evaluation
    │   ├── components/                  # AudioUploader, AudioRecorder (MediaRecorder), TranscriptPanel, SoapNotePanel, PatientSummaryPanel, FhirExportPanel
    │   ├── api/client.ts                # Typed REST client with XHR upload progress
    │   └── types/clinical.ts            # TypeScript domain models
    └── package.json
```

### Evaluation of Starter Resources (Problem Statement)
- **Whisper / `faster-whisper`**: Selected as the primary Hinglish ASR backend (`task="transcribe"`, never `"translate"`), prompted with Indian OPD medical terminology so code-mixed Hindi + English drug names, dosages, and vitals are preserved.
- **IndicWhisper (AI4Bharat)**: Integrated as an optional `INDIC_WHISPER` provider adapter for side-by-side benchmarking. Pure regional Indic models perform strongly on monolingual Hindi/Tamil but frequently transliterate English drug names (`Azithromycin`, `Metformin`), so multilingual Whisper is preferred for Hinglish OPD audio.
- **MTS-Dialog & ACL-Bench**: Used to inform our 12-category OPD extraction schema, SOAP section boundaries, and evidence-attribution/hallucination-verification benchmark design (since MTS-Dialog is English-only and does not directly cover Hinglish code-switching).

---

## 2. Technology Stack

- **Frontend**: React 18, TypeScript, Vite 6, Tailwind CSS 4, Lucide Icons, Recharts.
- **Backend**: Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.x, Uvicorn, HTTPX, Mutagen.
- **Database**: SQLite by default (`vaaniveda.db`), structured via SQLAlchemy for drop-in PostgreSQL migration (`DATABASE_URL=postgresql+psycopg://...`).
- **AI / ML**: `faster-whisper` / OpenAI Whisper API / IndicWhisper (STT), OpenAI / Gemini / Ollama / deterministic `local_nlp` (Clinical Extraction & SOAP), plus an independent Hinglish/Tamil-English Evidence Linking & Verification engine.

---

## 3. Installation

### Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Initialize the database (add `--seed-demo` to populate 4 clearly labeled synthetic demo consultations):
```powershell
python init_db.py --seed-demo
```

### Frontend Setup
```powershell
cd frontend
npm install
```

---

## 4. Environment Variables & Secure API Key Configuration

All API keys are loaded strictly on the **backend** via `python-dotenv` from `backend/.env` and are **never exposed** to the React frontend or printed in application logs. `backend/.env`, SQLite databases, and uploaded audio files are excluded via `.gitignore`.

### Step 1: Create `backend/.env`
Copy the template if `backend/.env` does not already exist:
```powershell
copy backend\.env.example backend\.env
```

### Step 2: Configure Your Preferred LLM Provider
Set `LLM_PROVIDER` in `backend/.env` to switch between **Gemini**, **OpenAI**, **Groq**, **Ollama**, or offline **`local_nlp`** without changing any code:

| Provider | `LLM_PROVIDER` Value | Required Key Variable | Default Model |
|---|---|---|---|
| **Google Gemini** | `gemini` | `GEMINI_API_KEY` | `gemini-2.0-flash` |
| **OpenAI** | `openai` | `OPENAI_API_KEY` | `gpt-4o-mini` |
| **Groq** | `groq` | `GROQ_API_KEY` | `llama-3.3-70b-versatile` |
| **Auto-select** | `auto` | Picks first set key (`Gemini` -> `OpenAI` -> `Groq` -> `local_nlp`) | — |
| **Offline Local NLP** | `local_nlp` | *(none required)* | Deterministic clinical NLP |

Example (`backend/.env` using Groq):
```dotenv
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=llama-3.3-70b-versatile
```

Example (`backend/.env` using Gemini):
```dotenv
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.0-flash
```

Example (`backend/.env` using OpenAI):
```dotenv
LLM_PROVIDER=openai
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o-mini
```

**Startup & Runtime Validation:**
- At backend startup, VaaniVeda validates `LLM_PROVIDER` and checks that the required API key is present (without logging the key).
- If a provider is explicitly selected (e.g., `LLM_PROVIDER=gemini`) without a valid key, the backend logs a clear warning, reports the missing credential in **System & Evaluation** (`/api/system/status`), and safely falls back to `local_nlp` instead of crashing.
- Invalid or unauthorized credentials (HTTP `401`/`403`) return a clear redacted error message.

### Other Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./vaaniveda.db` | SQLite or PostgreSQL connection string |
| `STT_PROVIDER` | `auto` | `auto`, `faster_whisper`, `openai_whisper`, `indic_whisper`, or `none` |
| `WHISPER_MODEL_SIZE` | `small` | `small`, `medium`, or `large-v3` (for `faster-whisper`) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama endpoint when `LLM_PROVIDER=ollama` |

### Local Speech-to-Text (`faster-whisper`)
`faster-whisper` (with bundled PyAV audio decoding for WAV, MP3, M4A, WEBM, OGG, FLAC) is included in `backend/requirements.txt`.
- Set `STT_PROVIDER=auto` (default) or `STT_PROVIDER=faster_whisper` in `backend/.env`.
- Configure model size via `WHISPER_MODEL_SIZE` (`tiny`, `base`, `small`, `medium`, or `large-v3`). `small` (default) offers a good CPU speed/accuracy balance for Hinglish OPD audio; `medium` improves Hindi-English code-switching accuracy if you have more RAM/CPU or a CUDA GPU (`WHISPER_DEVICE=cuda`, `WHISPER_COMPUTE_TYPE=float16`).
- On the **first** live transcription, `faster-whisper` downloads the selected CTranslate2 model weights from Hugging Face and caches them locally.
- Transcription always uses `task="transcribe"` (never `"translate"`) with a Hinglish/Tamil-English clinical prompt so spoken terminology, numbers, and dosages are preserved with segment timestamps.
- Manual transcript entry/correction and Demonstration Mode remain available as transparent fallbacks whenever audio is unclear or STT is disabled (`STT_PROVIDER=none`).

---

## 5. Running the Application

Start the **Backend** (port `8000`):
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

Start the **Frontend** (port `5173`, proxies `/api` to `127.0.0.1:8000`):
```powershell
cd frontend
npm run dev
```

Open **http://localhost:5173** in your browser.

---

## 6. Running Automated Tests & Evaluation

### Automated Test Suite (`pytest`)
```powershell
cd backend
.\.venv\Scripts\pytest.exe tests -v
```

### Reproducible Pipeline Evaluation
```powershell
cd backend
.\.venv\Scripts\python.exe evaluation/evaluate_pipeline.py
```
You can also run the evaluation benchmark directly in the UI under **System & Evaluation**.

---

## 7. Using Demonstration Mode

1. On the **OPD Dashboard** or **New Consultation** page, click any scenario under **Synthetic Demo Mode** (6 scenarios: *Fever & Dry Cough*, *Headache & Dizziness*, *Type 2 Diabetes Follow-up*, *Epigastric Abdominal Pain*, *Hypertension Follow-up*, and *Tamil-English Fever & Sore Throat*).
2. Demo records are visibly badged **`DEMO`** everywhere and separated from real **`CLINICAL`** records.
3. Optional **Audit Challenge** statements (e.g., *"Blood pressure is normal at 120/80 mmHg"* when BP was never discussed, or *"Patient is taking Metformin regularly"* when the patient reported skipping doses) demonstrate real-time **Unsupported** and **Contradicted** flagging.
4. Click any SOAP statement or evidence chip to jump to and highlight its verbatim transcript segment and seek the audio player.

---

## 8. Current Limitations

- **Live STT requires optional model/API setup**: In environments without `faster-whisper` or `OPENAI_API_KEY`, real audio files are uploaded and playable, and transcription returns an explicit setup guide rather than simulated output.
- **Speaker Diarization**: Uses clinical utterance heuristics; integrating `pyannote.audio` is recommended for noisy multi-speaker OPDs.
- **Authentication**: Single-clinic local deployment mode; add OAuth2/JWT physician login before multi-doctor hospital deployment.
- **WER Benchmarking**: The `compute_wer()` utility is verified in tests; real audio WER benchmarking requires recorded Hinglish OPD audio with paired ground-truth transcripts.
