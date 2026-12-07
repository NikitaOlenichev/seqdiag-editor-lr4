"""Т1: создание и редактирование (DiagramController из ЛР№2)."""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.db import get_db
from app.services import DiagramService

router = APIRouter(tags=["Т1 — редактирование"])


def _get_or_404(db: Session, model, obj_id: int, what: str):
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(404, f"{what} {obj_id} не найден(а)")
    return obj


@router.post("/projects", response_model=schemas.ProjectOut, status_code=201)
def create_project(data: schemas.ProjectIn, db: Session = Depends(get_db)):
    p = models.ProjectORM(name=data.name, versions=[])
    db.add(p)
    db.commit()
    return p


@router.get("/projects", response_model=list[schemas.ProjectOut])
def list_projects(limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    return db.scalars(select(models.ProjectORM).order_by(models.ProjectORM.id).limit(min(limit, 500)).offset(offset)).all()


@router.get("/projects/{project_id}", response_model=schemas.ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, models.ProjectORM, project_id, "проект")


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: int, db: Session = Depends(get_db)):
    db.delete(_get_or_404(db, models.ProjectORM, project_id, "проект"))
    db.commit()
    return Response(status_code=204)


@router.post("/projects/{project_id}/diagrams", response_model=schemas.DiagramOut, status_code=201)
def create_diagram(project_id: int, data: schemas.DiagramIn, db: Session = Depends(get_db)):
    _get_or_404(db, models.ProjectORM, project_id, "проект")
    d = models.DiagramORM(project_id=project_id, name=data.name)
    db.add(d)
    db.commit()
    return d


@router.get("/diagrams/{diagram_id}", response_model=schemas.DiagramFull)
def get_diagram(diagram_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, models.DiagramORM, diagram_id, "диаграмма")


@router.delete("/diagrams/{diagram_id}", status_code=204)
def delete_diagram(diagram_id: int, db: Session = Depends(get_db)):
    db.delete(_get_or_404(db, models.DiagramORM, diagram_id, "диаграмма"))
    db.commit()
    return Response(status_code=204)


@router.post("/diagrams/{diagram_id}/participants", response_model=schemas.ParticipantOut, status_code=201)
def add_participant(diagram_id: int, data: schemas.ParticipantIn, db: Session = Depends(get_db)):
    return DiagramService(db).add_participant(diagram_id, data)


@router.delete("/participants/{participant_id}", status_code=204)
def delete_participant(participant_id: int, db: Session = Depends(get_db)):
    """ФТ-04: сообщения участника удаляются каскадно (ondelete=CASCADE и явное удаление)."""
    p = _get_or_404(db, models.ParticipantORM, participant_id, "участник")
    db.query(models.MessageORM).filter(
        (models.MessageORM.source_id == p.id) | (models.MessageORM.target_id == p.id)).delete()
    db.delete(p)
    db.commit()
    return Response(status_code=204)


@router.post("/diagrams/{diagram_id}/messages", response_model=schemas.MessageOut, status_code=201)
def add_message(diagram_id: int, data: schemas.MessageIn, db: Session = Depends(get_db)):
    return DiagramService(db).add_message(diagram_id, data)


@router.delete("/messages/{message_id}", status_code=204)
def delete_message(message_id: int, db: Session = Depends(get_db)):
    db.delete(_get_or_404(db, models.MessageORM, message_id, "сообщение"))
    db.commit()
    return Response(status_code=204)


@router.post("/diagrams/{diagram_id}/fragments", response_model=schemas.FragmentOut, status_code=201)
def add_fragment(diagram_id: int, data: schemas.FragmentIn, db: Session = Depends(get_db)):
    return DiagramService(db).add_fragment(diagram_id, data)
