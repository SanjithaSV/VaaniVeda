from tests.conftest import make_wav_bytes


def _create_base_consultation(client):
    resp = client.post(
        "/api/consultations",
        json={
            "title": "Audio Test OPD",
            "language_mode": "hinglish",
            "patient": {"name": "Test Patient", "age": 35, "gender": "male", "preferred_language": "hindi"},
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_valid_wav_upload_and_private_stream(client):
    cid = _create_base_consultation(client)
    wav_data = make_wav_bytes(1.0)
    resp = client.post(
        f"/api/consultations/{cid}/audio",
        files={"file": ("opd_sample.wav", wav_data, "audio/wav")},
        data={"source_type": "upload"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["original_filename"] == "opd_sample.wav"
    assert body["source_type"] == "upload"
    assert body["duration_seconds"] == 1.0
    # Must never expose filesystem path in API response
    assert "stored_filename" not in body
    assert ":\\" not in str(body)

    stream_resp = client.get(f"/api/consultations/{cid}/audio")
    assert stream_resp.status_code == 200
    assert len(stream_resp.content) == len(wav_data)


def test_recording_submission_webm(client):
    cid = _create_base_consultation(client)
    fake_webm = b"\x1a\x45\xdf\xa3" + b"\x00" * 512
    resp = client.post(
        f"/api/consultations/{cid}/audio",
        files={"file": ("browser-recording.webm", fake_webm, "audio/webm")},
        data={"source_type": "recording"},
    )
    assert resp.status_code == 200
    assert resp.json()["source_type"] == "recording"


def test_reject_invalid_extension_and_empty_file(client):
    cid = _create_base_consultation(client)
    bad_ext = client.post(
        f"/api/consultations/{cid}/audio",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_ext.status_code == 400

    empty_wav = client.post(
        f"/api/consultations/{cid}/audio",
        files={"file": ("empty.wav", b"", "audio/wav")},
    )
    assert empty_wav.status_code == 400
