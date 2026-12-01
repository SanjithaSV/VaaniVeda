def test_full_end_to_end_clinical_workflow(client):
    # 1. Create real consultation
    c_resp = client.post(
        "/api/consultations",
        json={
            "title": "Hinglish OPD Fever Visit",
            "language_mode": "hinglish",
            "patient": {"name": "Vikram Singh", "age": 38, "gender": "male", "preferred_language": "hindi"},
            "doctor": {"name": "Dr. Ananya Sharma"},
        },
    )
    assert c_resp.status_code == 201
    cid = c_resp.json()["id"]
    assert c_resp.json()["is_demo"] is False

    # 2. Enter/correct transcript segments
    t_resp = client.put(
        f"/api/consultations/{cid}/transcript",
        json={
            "segments": [
                {"segment_index": 0, "speaker": "Doctor", "start_time": 0.0, "end_time": 4.0, "text": "Namaste Vikram ji, kya takleef hai?"},
                {"segment_index": 1, "speaker": "Patient", "start_time": 4.5, "end_time": 12.0, "text": "Doctor, teen din se bukhar hai aur kal se khansi shuru hui hai. Koi allergy nahi hai."},
                {"segment_index": 2, "speaker": "Doctor", "start_time": 12.5, "end_time": 21.0, "text": "Temperature 101.4 degree Fahrenheit hai aur SpO2 98% hai. Yeh viral fever lag raha hai."},
                {"segment_index": 3, "speaker": "Doctor", "start_time": 21.5, "end_time": 30.0, "text": "Dolo 650 mg subah shaam khane ke baad 3 days ke liye le lijiye. 3 days mein follow-up aana."},
            ]
        },
    )
    assert t_resp.status_code == 200
    assert t_resp.json()["transcript"]["is_edited"] is True

    # 3. Generate clinical extraction + SOAP + evidence linking + verification
    g_resp = client.post(f"/api/consultations/{cid}/generate")
    assert g_resp.status_code == 200
    detail = g_resp.json()
    assert detail["soap_note"] is not None
    assert detail["soap_note"]["is_approved"] is False
    assert len(detail["entities"]) >= 5
    assert len(detail["prescriptions"]) >= 1

    # 4. Add an unsupported statement and verify safety gate blocks unacknowledged approval
    add_resp = client.post(
        f"/api/consultations/{cid}/statements",
        json={"section": "O", "subsection": "Vital Signs", "text": "Blood pressure is normal at 120/80 mmHg."},
    )
    assert add_resp.status_code == 201
    bad_stmt = add_resp.json()
    assert bad_stmt["verification"]["status"] == "UNSUPPORTED"

    blocked_approve = client.post(
        f"/api/consultations/{cid}/approve",
        json={"doctor_name": "Dr. Ananya Sharma", "acknowledge_flagged": False},
    )
    assert blocked_approve.status_code == 409

    # 5. Remove the unsupported statement and approve cleanly
    rm_resp = client.patch(
        f"/api/consultations/{cid}/statements/{bad_stmt['id']}",
        json={"is_removed": True},
    )
    assert rm_resp.status_code == 200
    assert rm_resp.json()["is_removed"] is True

    ok_approve = client.post(
        f"/api/consultations/{cid}/approve",
        json={"doctor_name": "Dr. Ananya Sharma", "acknowledge_flagged": False},
    )
    assert ok_approve.status_code == 200
    assert ok_approve.json()["approval_status"] == "approved"
    assert ok_approve.json()["soap_note"]["is_approved"] is True

    # 6. Patient summary in Hindi, English, Tamil-English
    for lang in ("hindi", "english", "tamil_english"):
        sum_resp = client.post(
            f"/api/consultations/{cid}/patient-summary",
            json={"language": lang},
        )
        assert sum_resp.status_code == 200
        assert sum_resp.json()["is_approved_note"] is True
        assert len(sum_resp.json()["medicines_prescribed"]) >= 1

    # 7. Dashboard reflects real record
    dash = client.get("/api/dashboard").json()
    assert dash["real_consultations"] == 1
    assert dash["approved_consultations"] == 1

    # 8. Delete consultation
    del_resp = client.delete(f"/api/consultations/{cid}")
    assert del_resp.status_code == 204
    assert client.get(f"/api/consultations/{cid}").status_code == 404
