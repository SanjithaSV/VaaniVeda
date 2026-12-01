import importlib.util
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import httpx

from app.config import settings


HINGLISH_CLINICAL_PROMPT = (
    "Indian OPD doctor-patient consultation in Hinglish (Hindi-English code-mixed). "
    "Preserve medical terms, numbers, vitals, dosages: Paracetamol, Dolo 650, Azithromycin, "
    "Metformin, Amlodipine, Telmisartan, Pantoprazole, Ondansetron, Cetirizine, BP, SpO2, "
    "HbA1c, CBC, FBS, PPBS, bukhar, khansi, sir dard, chakkar, pet dard, subah shaam, BD, TDS, OD."
)

HINGLISH_HOTWORDS = (
    "Paracetamol Dolo 650 Azithromycin Azithral Metformin Glycomet Glimepiride Amlodipine "
    "Telmisartan Pantoprazole Pan 40 Ondansetron Cetirizine Betahistine Vertin ORS "
    "BP SpO2 HbA1c CBC FBS PPBS KFT LFT ECG USG bukhar khansi sir dard chakkar pet dard "
    "acidity diabetes hypertension subah shaam BD TDS OD SOS"
)

TAMIL_ENGLISH_CLINICAL_PROMPT = (
    "Indian OPD doctor-patient consultation in Tamil-English (Tanglish) code-mixed speech. "
    "Preserve medical terms, numbers, vitals, dosages: Paracetamol, Azithromycin, Metformin, "
    "kaichal, irumal, thalai vali, vayiru vali, BP, SpO2, morning night, BD, TDS, OD."
)

TAMIL_ENGLISH_HOTWORDS = (
    "Paracetamol Dolo 650 Azithromycin Cetirizine Metformin Amlodipine Pantoprazole "
    "BP SpO2 HbA1c CBC kaichal irumal thalai vali thondai vali vayiru vali vaanthi BD TDS OD SOS"
)


class STTUnavailableError(RuntimeError):
    """Raised when no real speech-to-text backend is installed or configured."""


class STTTranscriptionError(RuntimeError):
    """Raised when speech-to-text fails to decode audio, load model, or detect speech."""


@dataclass
class TranscribedSegment:
    segment_index: int
    speaker: str
    start_time: float
    end_time: float
    text: str
    confidence: Optional[float] = None


@dataclass
class TranscriptionResult:
    full_text: str
    segments: List[TranscribedSegment]
    language_detected: str
    provider: str
    average_confidence: Optional[float]


class BaseSTTProvider(ABC):
    name: str = "base"

    @abstractmethod
    def is_available(self) -> bool:
        ...

    @abstractmethod
    def transcribe(self, file_path: Path, language_mode: str = "hinglish") -> TranscriptionResult:
        ...


def _decode_audio_to_16k_mono(file_path: Path):
    """
    Decodes WAV/MP3/M4A/WEBM/OGG/FLAC into a 16 kHz mono float32 numpy array using PyAV.
    Avoids faster-whisper's internal av.open(..., metadata_errors='ignore') call, which
    raises TypeError on PyAV >= 19.
    """
    import av  # type: ignore
    import numpy as np  # type: ignore

    resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
    chunks = []
    with av.open(str(file_path), mode="r") as container:
        audio_streams = [s for s in container.streams if s.type == "audio"]
        if not audio_streams:
            raise STTTranscriptionError(f"No audio stream found inside '{file_path.name}'.")
        stream = audio_streams[0]
        for frame in container.decode(stream):
            for resampled in resampler.resample(frame):
                arr = resampled.to_ndarray()
                if arr.ndim == 2:
                    arr = arr[0]
                chunks.append(arr.astype(np.float32, copy=False))
        # Flush resampler
        for resampled in resampler.resample(None):
            arr = resampled.to_ndarray()
            if arr.ndim == 2:
                arr = arr[0]
            chunks.append(arr.astype(np.float32, copy=False))

    if not chunks:
        raise STTTranscriptionError(f"Decoded 0 audio samples from '{file_path.name}'.")
    return np.concatenate(chunks)


class FasterWhisperProvider(BaseSTTProvider):
    name = "faster_whisper"
    _model = None
    _batched_pipeline = None
    _model_key = None

    def is_available(self) -> bool:
        return importlib.util.find_spec("faster_whisper") is not None

    def _get_model(self):
        key = (settings.whisper_model_size, settings.whisper_device, settings.whisper_compute_type)
        if self._model is None or self._model_key != key:
            try:
                from faster_whisper import BatchedInferencePipeline, WhisperModel  # type: ignore

                self._model = WhisperModel(
                    settings.whisper_model_size,
                    device=settings.whisper_device,
                    compute_type=settings.whisper_compute_type,
                )
                self._batched_pipeline = BatchedInferencePipeline(model=self._model)
                self._model_key = key
            except Exception as exc:
                raise STTTranscriptionError(
                    f"Failed to load faster-whisper model '{settings.whisper_model_size}' "
                    f"(device={settings.whisper_device}, compute_type={settings.whisper_compute_type}): {exc}"
                ) from exc
        return self._model

    def transcribe(self, file_path: Path, language_mode: str = "hinglish") -> TranscriptionResult:
        model = self._get_model()
        prompt = (
            TAMIL_ENGLISH_CLINICAL_PROMPT
            if language_mode == "tamil_english"
            else HINGLISH_CLINICAL_PROMPT
        )
        hotwords = (
            TAMIL_ENGLISH_HOTWORDS
            if language_mode == "tamil_english"
            else HINGLISH_HOTWORDS
        )
        # Keep task="transcribe" (never "translate") to preserve Hinglish/code-mixed speech & medical terms.
        lang_hint = None if language_mode in ("hinglish", "tamil_english") else "en"

        try:
            audio_array = _decode_audio_to_16k_mono(file_path)
        except STTTranscriptionError:
            raise
        except Exception as exc:
            raise STTTranscriptionError(
                f"Could not decode audio file '{file_path.name}': {exc}"
            ) from exc

        vad_params = {
            "min_silence_duration_ms": 400,
            "speech_pad_ms": 250,
        }
        batch_size = max(1, int(getattr(settings, "whisper_batch_size", 8) or 1))
        # Use BatchedInferencePipeline for longer OPD recordings (>20s) when batch_size > 1
        use_batched = (
            self._batched_pipeline is not None
            and batch_size > 1
            and len(audio_array) > 16000 * 20
        )

        def _run_decode(use_vad: bool):
            if use_batched and use_vad:
                raw_segs, info = self._batched_pipeline.transcribe(
                    audio_array,
                    batch_size=batch_size,
                    task="transcribe",
                    language=lang_hint,
                    initial_prompt=prompt,
                    hotwords=hotwords,
                    vad_parameters=vad_params,
                    beam_size=5,
                )
            else:
                raw_segs, info = model.transcribe(
                    audio_array,
                    task="transcribe",
                    language=lang_hint,
                    initial_prompt=prompt,
                    hotwords=hotwords,
                    vad_filter=use_vad,
                    vad_parameters=vad_params if use_vad else None,
                    beam_size=5,
                    condition_on_previous_text=True,
                )
            return list(raw_segs), info

        try:
            raw_segments, info = _run_decode(use_vad=True)
            if not raw_segments:
                # Retry without VAD in case speech is soft or very short
                raw_segments, info = _run_decode(use_vad=False)
        except Exception as exc:
            raise STTTranscriptionError(
                f"faster-whisper could not transcribe '{file_path.name}': {exc}"
            ) from exc

        segments: List[TranscribedSegment] = []
        confidences: List[float] = []
        for seg in raw_segments:
            text = (seg.text or "").strip()
            if not text:
                continue
            avg_logprob = getattr(seg, "avg_logprob", None)
            conf = round(max(0.0, min(1.0, math.exp(avg_logprob))), 3) if avg_logprob is not None else None
            if conf is not None:
                confidences.append(conf)
            segments.append(
                TranscribedSegment(
                    segment_index=len(segments),
                    speaker=_infer_speaker_heuristic(text, len(segments)),
                    start_time=round(float(seg.start), 2),
                    end_time=round(float(seg.end), 2),
                    text=text,
                    confidence=conf,
                )
            )

        if not segments:
            raise STTTranscriptionError(
                "No intelligible speech was detected in the uploaded audio. "
                "Please verify the audio recording is clear and not silent, or enter the transcript manually."
            )

        full_text = " ".join(s.text for s in segments)
        avg_conf = round(sum(confidences) / len(confidences), 3) if confidences else None
        return TranscriptionResult(
            full_text=full_text,
            segments=segments,
            language_detected=getattr(info, "language", language_mode) or language_mode,
            provider=f"faster_whisper:{settings.whisper_model_size}",
            average_confidence=avg_conf,
        )


class OpenAIWhisperProvider(BaseSTTProvider):
    name = "openai_whisper"

    def is_available(self) -> bool:
        return bool(settings.openai_api_key.strip())

    def transcribe(self, file_path: Path, language_mode: str = "hinglish") -> TranscriptionResult:
        prompt = (
            TAMIL_ENGLISH_CLINICAL_PROMPT
            if language_mode == "tamil_english"
            else HINGLISH_CLINICAL_PROMPT
        )
        headers = {"Authorization": f"Bearer {settings.openai_api_key.strip()}"}
        with open(file_path, "rb") as f:
            files = {"file": (file_path.name, f, "application/octet-stream")}
            data = {
                "model": "whisper-1",
                "response_format": "verbose_json",
                "prompt": prompt,
                "timestamp_granularities[]": "segment",
            }
            with httpx.Client(timeout=120.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/audio/transcriptions",
                    headers=headers,
                    files=files,
                    data=data,
                )
        if resp.status_code >= 400:
            raise STTUnavailableError(
                f"OpenAI Whisper API returned HTTP {resp.status_code}: {resp.text[:300]}"
            )
        payload = resp.json()
        raw_segments = payload.get("segments") or []
        segments: List[TranscribedSegment] = []
        confidences: List[float] = []
        for seg in raw_segments:
            text = (seg.get("text") or "").strip()
            if not text:
                continue
            avg_lp = seg.get("avg_logprob")
            conf = round(max(0.0, min(1.0, math.exp(avg_lp))), 3) if avg_lp is not None else None
            if conf is not None:
                confidences.append(conf)
            segments.append(
                TranscribedSegment(
                    segment_index=len(segments),
                    speaker=_infer_speaker_heuristic(text, len(segments)),
                    start_time=round(float(seg.get("start", 0.0)), 2),
                    end_time=round(float(seg.get("end", 0.0)), 2),
                    text=text,
                    confidence=conf,
                )
            )
        if not segments and payload.get("text"):
            segments.append(
                TranscribedSegment(
                    segment_index=0,
                    speaker="Unknown",
                    start_time=0.0,
                    end_time=float(payload.get("duration") or 0.0),
                    text=payload["text"].strip(),
                    confidence=None,
                )
            )
        full_text = (payload.get("text") or " ".join(s.text for s in segments)).strip()
        avg_conf = round(sum(confidences) / len(confidences), 3) if confidences else None
        return TranscriptionResult(
            full_text=full_text,
            segments=segments,
            language_detected=payload.get("language") or language_mode,
            provider="openai_whisper:whisper-1",
            average_confidence=avg_conf,
        )


class IndicWhisperProvider(BaseSTTProvider):
    """
    AI4Bharat IndicWhisper / HuggingFace ASR adapter.
    Note: Monolingual IndicWhisper models excel at pure Hindi/Tamil speech but often
    transliterate English medical terms (e.g. 'Azithromycin', 'Metformin'). For Hinglish
    OPD consultations, multilingual Whisper (small/medium/large-v3) is generally preferred,
    while IndicWhisper is exposed here for side-by-side evaluation and regional-heavy audio.
    """

    name = "indic_whisper"
    _pipe = None

    def is_available(self) -> bool:
        return (
            importlib.util.find_spec("transformers") is not None
            and importlib.util.find_spec("torch") is not None
        )

    def transcribe(self, file_path: Path, language_mode: str = "hinglish") -> TranscriptionResult:
        if self._pipe is None:
            from transformers import pipeline  # type: ignore

            self._pipe = pipeline(
                "automatic-speech-recognition",
                model=settings.indic_whisper_model_id,
                return_timestamps=True,
            )
        result = self._pipe(str(file_path))
        chunks = result.get("chunks") or []
        segments: List[TranscribedSegment] = []
        for idx, ch in enumerate(chunks):
            ts = ch.get("timestamp") or (0.0, 0.0)
            text = (ch.get("text") or "").strip()
            if not text:
                continue
            segments.append(
                TranscribedSegment(
                    segment_index=len(segments),
                    speaker=_infer_speaker_heuristic(text, len(segments)),
                    start_time=round(float(ts[0] or 0.0), 2),
                    end_time=round(float(ts[1] or (ts[0] or 0.0)), 2),
                    text=text,
                    confidence=None,
                )
            )
        full_text = (result.get("text") or " ".join(s.text for s in segments)).strip()
        return TranscriptionResult(
            full_text=full_text,
            segments=segments,
            language_detected=language_mode,
            provider=f"indic_whisper:{settings.indic_whisper_model_id}",
            average_confidence=None,
        )


def _infer_speaker_heuristic(text: str, index: int) -> str:
    lower = text.lower()
    doctor_cues = (
        "kya takleef", "bataiye", "bp check", "examine", "stethoscope", "prescribe",
        "likh raha", "likh rahi", "dawai", "tablet", "tab ", "capsule", "syrup",
        "follow up", "follow-up", "test karwa", "cbc", "hba1c", "diagnosis",
        "aapko ", "aapki ", "enakkaga", "enna problem", "test pannunga", "tablet edunga",
    )
    patient_cues = (
        "doctor", "mujhe ", "mere ", "mera ", "meri ", "main ", "hum ",
        "teen din se", "kal se", "raat ko", "enaku ", "naan ", "doctor sir",
    )
    doc_hits = sum(1 for cue in doctor_cues if cue in lower)
    pat_hits = sum(1 for cue in patient_cues if cue in lower)
    if doc_hits > pat_hits:
        return "Doctor"
    if pat_hits > doc_hits:
        return "Patient"
    return "Doctor" if index % 2 == 0 else "Patient"


_PROVIDERS = {
    "faster_whisper": FasterWhisperProvider(),
    "openai_whisper": OpenAIWhisperProvider(),
    "indic_whisper": IndicWhisperProvider(),
}


def get_stt_status() -> Tuple[str, bool, Optional[str]]:
    configured = settings.stt_provider.lower().strip()
    if configured == "none":
        return (
            "none",
            False,
            "STT_PROVIDER is set to 'none'. Configure faster-whisper (local) or OPENAI_API_KEY (Whisper API), or edit/paste a transcript manually.",
        )

    if configured != "auto" and configured in _PROVIDERS:
        prov = _PROVIDERS[configured]
        if prov.is_available():
            return (prov.name, True, None)
        return (
            "unavailable",
            False,
            f"Configured STT provider '{configured}' is not available. Install its dependencies or set OPENAI_API_KEY in backend/.env.",
        )

    # Auto selection order: faster_whisper (local) -> openai_whisper (API) -> indic_whisper (local HF)
    for name in ("faster_whisper", "openai_whisper", "indic_whisper"):
        if _PROVIDERS[name].is_available():
            return (name, True, None)

    return (
        "unavailable",
        False,
        (
            "No live Speech-to-Text backend is installed or configured. "
            "To enable real audio transcription, either: (1) install 'faster-whisper' in the backend virtualenv, "
            "or (2) set OPENAI_API_KEY in backend/.env to use OpenAI Whisper API. "
            "You can also enter/correct transcripts manually or explore the clearly labeled Demonstration Mode."
        ),
    )


def transcribe_audio(file_path: Path, language_mode: str = "hinglish") -> TranscriptionResult:
    active_name, available, setup_msg = get_stt_status()
    if not available or active_name not in _PROVIDERS:
        raise STTUnavailableError(setup_msg or "Speech-to-Text provider is unavailable.")
    return _PROVIDERS[active_name].transcribe(file_path, language_mode=language_mode)
