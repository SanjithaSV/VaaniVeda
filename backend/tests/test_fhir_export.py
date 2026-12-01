def test_fhir_export_structure_and_safety(client):
    # Create fever_cough demo with audit challenges (includes unsupported BP & diabetes)
    demo_resp = client.post("/api/demo/scenarios/fever_cough/create?include_audit_challenges=true")
    assert demo_resp.status_code == 201
    cid = demo_resp.json()["id"]

    fhir_resp = client.get(f"/api/consultations/{cid}/fhir")
    assert fhir_resp.status_code == 200
    bundle = fhir_resp.json()
    assert bundle["resourceType"] == "Bundle"
    assert bundle["type"] == "collection"

    resource_types = [entry["resource"]["resourceType"] for entry in bundle["entry"]]
    assert "Composition" in resource_types
    assert "Patient" in resource_types
    assert "Encounter" in resource_types
    assert "Observation" in resource_types
    assert "Condition" in resource_types
    assert "MedicationRequest" in resource_types
    assert "ServiceRequest" in resource_types

    # Verify unsupported BP (120/80) was NOT exported into FHIR Observations
    obs_texts = [
        e["resource"]["valueString"].lower()
        for e in bundle["entry"]
        if e["resource"]["resourceType"] == "Observation"
    ]
    assert not any("120/80" in t for t in obs_texts)
    assert any("101.2" in t for t in obs_texts)
