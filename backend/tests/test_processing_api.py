import uuid

from backend.tests.processing_helpers import JOB, RESUME, pdf_bytes
from backend.tests.test_workflow_api import api
from backend.tests.test_workflow_execution import workflow
from backend.tests.workflow_helpers import drain


def test_pdf_upload_real_run_and_private_result(api):
    browser, store, _ = api
    client, owner, headers = browser()
    uploaded = client.post("/api/v1/resumes/upload", files={"file": ("resume.pdf", pdf_bytes(), "text/plain")}, headers=headers)
    assert uploaded.status_code == 201 and "Python" in uploaded.json()["extracted_text"]
    resume_id = uploaded.json()["id"]
    created = client.post("/api/v1/runs", json={"workflow_type": "resume_analysis", "idempotency_key": "actual-pdf-analysis", "input_data": {"resume_id": resume_id, "provider": "deterministic_test", "job": {"description": JOB}}}, headers=headers)
    assert created.status_code == 202
    run_id = uuid.UUID(created.json()["id"])
    assert drain(store, owner["id"], run_id).status == "COMPLETED"
    result = client.get(f"/api/v1/runs/{run_id}/results")
    assert result.status_code == 200 and result.json()["compatibility"]["overall_score"] == 80
    other, _, other_headers = browser()
    assert other.get(f"/api/v1/resumes/{resume_id}").status_code == 404
    assert other.delete(f"/api/v1/resumes/{resume_id}", headers=other_headers).status_code == 404
    assert other.get(f"/api/v1/runs/{run_id}/results").status_code == 404
    assert other.post(f"/api/v1/runs/{run_id}/provide-input", json={"idempotency_key": "foreign-continuation", "description": JOB}, headers=other_headers).status_code == 404
    assert client.delete(f"/api/v1/resumes/{resume_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/runs/{run_id}").status_code == 404


def test_resume_csrf_validation_limits_and_capabilities(api):
    browser, _, _ = api
    client, _, headers = browser()
    assert client.post("/api/v1/resumes", json={"text": RESUME}).status_code == 403
    assert client.post("/api/v1/resumes", json={"text": ""}, headers=headers).status_code == 422
    assert client.post("/api/v1/resumes/upload", files={"file": ("bad.exe", b"not executable here")}, headers=headers).status_code == 422
    assert client.post("/api/v1/resumes/upload", files={"file": ("large.txt", b"x" * (5 * 1024 * 1024 + 1))}, headers=headers).status_code == 413
    capabilities = client.get("/api/v1/capabilities").json()
    assert capabilities["max_upload_bytes"] == 5 * 1024 * 1024 and capabilities["file_types"] == ["pdf", "txt"]
    assert "api_key" not in str(capabilities) and "base_url" not in str(capabilities)


def test_live_consent_required_and_concurrent_run_limit(api):
    browser, _, _ = api
    client, _, headers = browser()
    resume = client.post("/api/v1/resumes", json={"text": RESUME}, headers=headers).json()
    body = {"workflow_type": "resume_analysis", "idempotency_key": "no-ai-consent-key", "input_data": {"resume_id": resume["id"], "provider": "openai", "job": {"description": JOB}}}
    assert client.post("/api/v1/runs", json=body, headers=headers).status_code == 422
    body["input_data"]["provider"] = "deterministic_test"
    for index in range(2):
        body["idempotency_key"] = f"concurrent-analysis-{index}"
        assert client.post("/api/v1/runs", json=body, headers=headers).status_code == 202
    body["idempotency_key"] = "third-concurrent-analysis"
    assert client.post("/api/v1/runs", json=body, headers=headers).status_code == 409


def test_upload_spooled_file_is_closed_after_processing(api, monkeypatch):
    import starlette.formparsers as forms
    original = forms.SpooledTemporaryFile
    files = []
    def tracked(*args, **kwargs):
        resource = original(*args, **kwargs)
        files.append(resource)
        return resource
    monkeypatch.setattr(forms, "SpooledTemporaryFile", tracked)
    browser, _, _ = api
    client, _, headers = browser()
    response = client.post("/api/v1/resumes/upload", files={"file": ("resume.pdf", pdf_bytes())}, headers=headers)
    assert response.status_code == 201
    assert files and all(resource.closed for resource in files)
