"""API tests for health, fictional samples, and in-memory analysis."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "bhumi-saathi"}


def test_index_serves_hindi_html() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "भूमि साथी" in response.text
    assert "https://upbhulekh.gov.in" in response.text


def test_samples_endpoint_returns_six_fictional_records() -> None:
    response = client.get("/api/samples")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 6
    sample_ids = {item["id"] for item in data}
    assert sample_ids == {
        "clean",
        "share_mismatch",
        "deceased_owner",
        "name_mismatch",
        "bank_charge",
        "combined_demo",
    }


def test_analyze_clean_sample() -> None:
    samples = client.get("/api/samples").json()
    clean = next(item for item in samples if item["id"] == "clean")["record"]

    response = client.post("/api/analyze", json=clean)
    assert response.status_code == 200
    body = response.json()
    assert body["overall_status"] == "clean"
    assert body["checklist"] == []
    assert body["official_portal_url"] == "https://upbhulekh.gov.in"
    assert "भूमि साथी" in body["voice_text_hi"]


def test_analyze_combined_demo_flags_all_four_checks() -> None:
    samples = client.get("/api/samples").json()
    combined = next(item for item in samples if item["id"] == "combined_demo")["record"]

    response = client.post("/api/analyze", json=combined)
    assert response.status_code == 200
    body = response.json()
    assert body["overall_status"] == "needs_check"
    assert len(body["checklist"]) == 4
    codes = {item["code"] for item in body["checklist"]}
    assert codes == {"shares", "deceased_owner", "name_match", "remarks_charge"}


def test_analyze_rejects_missing_required_fields() -> None:
    response = client.post("/api/analyze", json={"khata_number": ""})
    assert response.status_code == 422
