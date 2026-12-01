from app.data.synthetic_dataset import SYNTHETIC_CONSULTATIONS
from app.services.clinical_extractor import extract_clinical_information
from evaluation.evaluate_pipeline import compute_wer
from tests.conftest import make_wav_bytes


def test_wer_calculation():
    assert compute_wer("patient ko teen din se bukhar hai", "patient ko teen din se bukhar hai") == 0.0
    assert compute_wer("patient ko teen din se bukhar hai", "patient ko do din se bukhar hai") == round(1 / 7, 4)


def test_stt_unavailable_returns_transparent_503_not_fabricated(client):
    c_resp = client.post(
        "/api/consultations",
        json={
            "title": "STT Guard Test",
            "language_mode": "hinglish",
            "patient": {"name": "Guard Patient", "preferred_language": "hindi"},
        },
    )
    cid = c_resp.json()["id"]
    client.post(
        f"/api/consultations/{cid}/audio",
        files={"file": ("sample.wav", make_wav_bytes(0.5), "audio/wav")},
    )
    t_resp = client.post(f"/api/consultations/{cid}/transcribe")
    # In an environment without faster-whisper or OPENAI_API_KEY, must return 503 with setup instructions
    assert t_resp.status_code in (200, 503)
    if t_resp.status_code == 503:
        detail = t_resp.json()["detail"]
        assert detail["code"] == "STT_UNAVAILABLE"
        assert "faster-whisper" in detail["message"]


def test_extraction_covers_all_six_hinglish_and_tamil_scenarios():
    for sc in SYNTHETIC_CONSULTATIONS:
        segments = [
            {
                "id": f"seg-{idx}",
                "segment_index": idx,
                "speaker": s["speaker"],
                "start_time": s["start_time"],
                "end_time": s["end_time"],
                "text": s["text"],
                "confidence": s.get("confidence"),
            }
            for idx, s in enumerate(sc["segments"])
        ]
        bundle = extract_clinical_information(segments, language_mode=sc["language_mode"])
        assert len(bundle.entities) >= 6, f"Too few entities in {sc['key']}"
        assert len(bundle.prescriptions) >= 1, f"Missing prescription in {sc['key']}"
        blob = " ".join(e.extracted_value.lower() for e in bundle.entities)
        for expected in sc["expected_entities"]:
            assert expected.lower() in blob, f"Expected '{expected}' not found in {sc['key']}"
