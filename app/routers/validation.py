"""Т2: валидация диаграммы (ValidationController из ЛР№2)."""
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.domain.validator import Validator
from app.metrics import validation_runs
from app.services import DiagramRepository

router = APIRouter(tags=["Т2 — валидация"])


class IssueOut(BaseModel):
    rule_code: str
    severity: str
    element_id: int | None
    message: str


class ReportOut(BaseModel):
    diagram_id: int
    checked_at: datetime
    has_errors: bool
    issues: list[IssueOut]


@router.post("/diagrams/{diagram_id}/validate", response_model=ReportOut)
def validate_diagram(diagram_id: int, db: Session = Depends(get_db)):
    repo = DiagramRepository(db)
    report = Validator().run_validation(repo.to_domain(repo.get(diagram_id)))
    has_errors = report.has_errors()
    validation_runs.labels("errors" if has_errors else "ok").inc()
    return ReportOut(diagram_id=report.diagram_id, checked_at=report.checked_at,
                     has_errors=has_errors, issues=[IssueOut(**i.__dict__) for i in report.issues])
