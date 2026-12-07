import re
from unittest.mock import Mock

from fastapi.testclient import TestClient
from prometheus_client.parser import text_string_to_metric_families
from sqlalchemy.exc import OperationalError

from app.db import get_db
from app.main import app


def test_health_returns_503_if_database_is_unavailable(monkeypatch):
    database = Mock()
    database.execute.side_effect = OperationalError("SELECT 1", {}, RuntimeError("offline"))
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: database)
    response = TestClient(app).get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_metrics_export_counts_latency_and_route_templates():
    with TestClient(app) as client:
        client.get("/health")
        for project_id in (2_000_000_001, 2_000_000_002):
            assert client.get(f"/projects/{project_id}").status_code == 404
        response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert not re.search(r"200000000[12]", response.text)
    samples = [sample for family in text_string_to_metric_families(response.text) for sample in family.samples]
    route = {"handler": "/projects/{project_id}", "method": "GET", "status": "404"}
    assert any(s.name == "http_requests_total" and s.labels == route and s.value >= 2 for s in samples)
    assert any(s.name == "http_request_duration_seconds_count" and s.labels == route and s.value >= 2 for s in samples)
    assert not any(s.labels.get("handler") == "/metrics" for s in samples)
