"""Интеграционные тесты REST-интерфейса (запускаются в CI, где установлены FastAPI и SQLAlchemy)."""
import os
from pathlib import Path
from urllib.parse import unquote

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
os.environ["DATABASE_URL"] = "sqlite:///./test_api.db"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.routers import exchange  # noqa: E402

client = TestClient(app)


@pytest.fixture
def diagram():
    pid = client.post("/projects", json={"name": "Проект"}).json()["id"]
    did = client.post(f"/projects/{pid}/diagrams", json={"name": "Вход"}).json()["id"]
    u = client.post(f"/diagrams/{did}/participants", json={"name": "User", "type": "actor"}).json()["id"]
    a = client.post(f"/diagrams/{did}/participants", json={"name": "API", "position": 1}).json()["id"]
    return pid, did, u, a


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_t1_message_and_cascade_delete(diagram):
    _, did, u, a = diagram
    r = client.post(f"/diagrams/{did}/messages", json={"source_id": u, "target_id": a, "label": "login()"})
    assert r.status_code == 201
    assert client.delete(f"/participants/{a}").status_code == 204
    assert client.get(f"/diagrams/{did}").json()["messages"] == []


def test_t1_validation_errors(diagram):
    _, did, u, _ = diagram
    assert client.post(f"/diagrams/{did}/participants", json={"name": "  "}).status_code == 422
    assert client.post(f"/diagrams/{did}/fragments", json={"kind": "alt", "guards": ["x"]}).status_code == 422
    assert client.post(f"/diagrams/{did}/messages", json={"source_id": u, "target_id": 99999}).status_code == 422
    assert client.get("/diagrams/99999").status_code == 404


def test_t2_validate(diagram):
    _, did, _, _ = diagram
    client.post(f"/diagrams/{did}/fragments", json={"kind": "opt"})
    r = client.post(f"/diagrams/{did}/validate").json()
    assert {i["rule_code"] for i in r["issues"]} == {"V3", "V4"} and r["has_errors"] is False


def test_t3_export_import_roundtrip(diagram, monkeypatch, tmp_path):
    monkeypatch.setattr(exchange, "STORAGE_DIR", tmp_path / "Экспорт")
    pid, did, u, a = diagram
    client.post(f"/diagrams/{did}/messages", json={"source_id": u, "target_id": a, "label": "ping"})
    response = client.get(f"/diagrams/{did}/export?format=puml")
    assert response.status_code == 200
    assert Path(unquote(response.headers["X-Saved-To"])).read_bytes() == response.content
    code = response.text
    assert code.startswith("@startuml") and "P" in code
    r = client.post(f"/projects/{pid}/import", json={"code": code})
    assert r.status_code == 201 and r.json()["warnings"] == []
    d2 = client.get(f"/diagrams/{r.json()['diagram_id']}").json()
    assert [m["label"] for m in d2["messages"]] == ["ping"]


def test_t3_import_rejects_duplicate_names(diagram):
    pid = diagram[0]
    code = '@startuml\nparticipant "A" as X\nparticipant "A" as Y\nX -> Y : hi\n@enduml'
    assert client.post(f"/projects/{pid}/import", json={"code": code}).status_code == 422
