import json

import boto3
import pytest
from fastapi.testclient import TestClient

from app.main import app
from handler import handler  # lambda_fn/handler.py

client = TestClient(app)


def test_healthz():
    assert client.get("/healthz").json() == {"status": "ok"}


def test_validation_rejects_bad_throttle():
    assert client.post("/simulations", json={"throttle": 2}).status_code == 422


def test_unknown_job_404(aws):
    assert client.get("/simulations/nope").status_code == 404


def test_local_mode_completes_inline(aws, monkeypatch):
    monkeypatch.setenv("LOCAL_MODE", "true")
    job_id = client.post("/simulations", json={"duration_s": 20}).json()["job_id"]
    job = client.get(f"/simulations/{job_id}").json()
    assert job["status"] == "COMPLETED" and job["summary"]["top_speed_kmh"] > 0
    assert len(client.get(f"/simulations/{job_id}/result").json()["trace"]) > 0


def test_aws_flow_s3_event_triggers_lambda(aws, monkeypatch):
    """API uploads result to S3 -> (simulated) S3 event -> Lambda -> DynamoDB COMPLETED."""
    monkeypatch.delenv("LOCAL_MODE", raising=False)
    job_id = client.post("/simulations", json={"duration_s": 20}).json()["job_id"]
    assert client.get(f"/simulations/{job_id}").json()["status"] == "RUNNING"

    event = {"Records": [{"s3": {"bucket": {"name": "results-test"},
                                 "object": {"key": f"results/{job_id}.json"}}}]}
    assert handler(event)["completed"] == [job_id]
    job = client.get(f"/simulations/{job_id}").json()
    assert job["status"] == "COMPLETED" and "trace" not in job["summary"]


def test_failed_job_is_recorded(aws, monkeypatch):
    monkeypatch.setattr("app.main.simulate", lambda *a, **k: 1 / 0)
    job_id = client.post("/simulations", json={}).json()["job_id"]
    assert client.get(f"/simulations/{job_id}").json()["status"] == "FAILED"


def test_memory_store_works_without_aws(monkeypatch):
    monkeypatch.setenv("MEMORY_STORE", "true")
    monkeypatch.delenv("LOCAL_MODE", raising=False)
    assert client.get("/simulations/missing").status_code == 404
    job_id = client.post("/simulations", json={"duration_s": 10}).json()["job_id"]
    job = client.get(f"/simulations/{job_id}").json()
    assert job["status"] == "COMPLETED" and job["summary"]["top_speed_kmh"] > 0
    assert any(j["job_id"] == job_id for j in client.get("/simulations").json())
    assert len(client.get(f"/simulations/{job_id}/result").json()["trace"]) > 0
