"""Т3: экспорт и импорт PlantUML (ExportController, ExportService из ЛР№2)."""
import os
from enum import Enum
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import models
from app.db import get_db
from app.domain.plantuml import PlantUmlGenerator, PlantUmlParser
from app.domain.validator import Validator
from app.metrics import exports
from app.services import DiagramRepository

router = APIRouter(tags=["Т3 — экспорт и импорт"])
PLANTUML_URL = os.getenv("PLANTUML_URL", "http://plantuml:8080")
STORAGE_DIR = Path(os.getenv("STORAGE_DIR", "storage"))


class ExportFormat(str, Enum):
    puml = "puml"
    png = "png"
    svg = "svg"


class ImageRenderer:
    def render(self, code: str, fmt: ExportFormat) -> bytes:
        try:
            r = httpx.post(f"{PLANTUML_URL}/{fmt.value}", content=code.encode(), timeout=15)
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise HTTPException(502, f"PlantUML-сервер недоступен: {e}") from e
        return r.content


class FileStorage:
    def save_file(self, name: str, data: bytes) -> str:
        STORAGE_DIR.mkdir(parents=True, exist_ok=True)
        path = STORAGE_DIR / name
        path.write_bytes(data)
        return str(path)


class ExportService:
    MEDIA = {ExportFormat.puml: "text/plain; charset=utf-8", ExportFormat.png: "image/png", ExportFormat.svg: "image/svg+xml"}

    def export_diagram(self, diagram, fmt: ExportFormat) -> tuple[bytes, str]:
        """Сигнатура как в ЛР№2: ExportService.exportDiagram(diagram, format)."""
        code = PlantUmlGenerator().generate_plantuml(diagram)
        data = code.encode() if fmt == ExportFormat.puml else ImageRenderer().render(code, fmt)
        path = FileStorage().save_file(f"diagram_{diagram.id}.{fmt.value}", data)
        return data, path


@router.get("/diagrams/{diagram_id}/export")
def export_diagram(diagram_id: int, format: ExportFormat = ExportFormat.puml, db: Session = Depends(get_db)):
    repo = DiagramRepository(db)
    diagram = repo.to_domain(repo.get(diagram_id))
    try:
        data, path = ExportService().export_diagram(diagram, format)
    except Exception:
        exports.labels(format.value, "error").inc()
        raise
    exports.labels(format.value, "ok").inc()
    header_path = path if path.isascii() else quote(path, safe="/:\\")
    return Response(data, media_type=ExportService.MEDIA[format], headers={"X-Saved-To": header_path})


class ImportIn(BaseModel):
    code: str = Field(min_length=20, max_length=200_000)


class ImportOut(BaseModel):
    diagram_id: int
    warnings: list[str]
    validation_errors: int


@router.post("/projects/{project_id}/import", response_model=ImportOut, status_code=201)
def import_diagram(project_id: int, data: ImportIn, db: Session = Depends(get_db)):
    if db.get(models.ProjectORM, project_id) is None:
        raise HTTPException(404, f"проект {project_id} не найден")
    try:
        d, warnings = PlantUmlParser().parse(data.code)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    # импортированная модель проходит проверку Т2 (поток 4.2 → 3 из DFD ЛР№1)
    report = Validator().run_validation(d)
    dup = [i.message for i in report.issues if i.rule_code == "V2"]
    if dup:  # уникальность имён участников закреплена в БД — такую диаграмму сохранить нельзя
        raise HTTPException(422, "импорт отклонён: " + "; ".join(dup))
    dorm = models.DiagramORM(project_id=project_id, name=d.name)
    db.add(dorm)
    db.flush()
    pmap, fmap = {}, {}
    for p in d.participants:
        o = models.ParticipantORM(diagram_id=dorm.id, name=p.name, type=p.type, position=p.position)
        db.add(o); db.flush(); pmap[p.id] = o.id
    for f in d.fragments:
        o = models.FragmentORM(diagram_id=dorm.id, kind=f.kind, guards=f.guards, seq_order=f.seq_order)
        db.add(o); db.flush(); fmap[f.id] = o.id
    for m in d.messages:
        db.add(models.MessageORM(diagram_id=dorm.id, source_id=pmap.get(m.source_id), target_id=pmap.get(m.target_id),
                                 fragment_id=fmap.get(m.fragment_id), operand_no=m.operand_no,
                                 label=m.label, type=m.type, seq_order=m.seq_order))
    db.commit()
    return ImportOut(diagram_id=dorm.id, warnings=warnings,
                     validation_errors=sum(i.severity == "error" for i in report.issues))
