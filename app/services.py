"""DiagramRepository и DiagramService (Т1) — методы совпадают с диаграммой классов ЛР№2."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app import models
from app.domain.model import Diagram, Fragment, Message, Participant


class DiagramRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, diagram_id: int) -> models.DiagramORM:
        d = self.db.get(models.DiagramORM, diagram_id)
        if d is None:
            raise HTTPException(404, f"диаграмма {diagram_id} не найдена")
        return d

    def save(self, obj) -> None:
        self.db.add(obj)
        self.db.commit()

    def to_domain(self, d: models.DiagramORM) -> Diagram:
        """Перевод ORM-объекта в доменную модель для валидатора и генератора."""
        return Diagram(
            id=d.id, name=d.name,
            participants=[Participant(p.id, p.name, p.type, p.position) for p in d.participants],
            messages=[Message(m.id, m.source_id, m.target_id, m.label, m.type, m.seq_order, m.fragment_id, m.operand_no)
                      for m in d.messages],
            fragments=[Fragment(f.id, f.kind, list(f.guards or []), f.seq_order) for f in d.fragments],
        )


class DiagramService:
    def __init__(self, db: Session):
        self.repo = DiagramRepository(db)

    def add_participant(self, diagram_id: int, data) -> models.ParticipantORM:
        d = self.repo.get(diagram_id)
        p = models.ParticipantORM(diagram_id=d.id, **data.model_dump())
        self.repo.save(p)
        return p

    def add_message(self, diagram_id: int, data) -> models.MessageORM:
        d = self.repo.get(diagram_id)
        ids = {p.id for p in d.participants}
        for pid in (data.source_id, data.target_id):
            if pid not in ids:
                raise HTTPException(422, f"участник {pid} не принадлежит диаграмме {diagram_id}")
        if data.fragment_id is not None and data.fragment_id not in {f.id for f in d.fragments}:
            raise HTTPException(422, f"фрагмент {data.fragment_id} не принадлежит диаграмме {diagram_id}")
        m = models.MessageORM(diagram_id=d.id, **data.model_dump())
        self.repo.save(m)
        self.relayout(d)
        return m

    def add_fragment(self, diagram_id: int, data) -> models.FragmentORM:
        d = self.repo.get(diagram_id)
        f = models.FragmentORM(diagram_id=d.id, **data.model_dump())
        self.repo.save(f)
        return f

    def relayout(self, d: models.DiagramORM) -> None:
        """Пересчёт компоновки: участники по position, сообщения по seq_order без пропусков."""
        for i, p in enumerate(sorted(d.participants, key=lambda x: x.position)):
            p.position = i
        for i, m in enumerate(sorted(d.messages, key=lambda x: (x.seq_order, x.id))):
            m.seq_order = i
        self.repo.save(d)
