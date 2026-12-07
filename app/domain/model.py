"""Доменная модель редактора (классы из ЛР№2, шаблон Компоновщик).

Классы не зависят от FastAPI и SQLAlchemy, поэтому валидатор и генератор
PlantUML тестируются без базы данных.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ParticipantType(str, Enum):
    actor = "actor"
    participant = "participant"
    boundary = "boundary"
    control = "control"
    entity = "entity"
    database = "database"


class MessageType(str, Enum):
    sync = "sync"
    async_ = "async"
    reply = "reply"
    create = "create"
    destroy = "destroy"


class FragmentKind(str, Enum):
    alt = "alt"
    opt = "opt"
    loop = "loop"
    par = "par"
    break_ = "break"
    critical = "critical"


class DiagramElement:
    """Абстрактный элемент диаграммы (Компоновщик)."""

    id: int

    def accept(self, visitor):  # pragma: no cover - переопределяется
        raise NotImplementedError


@dataclass
class Participant(DiagramElement):
    id: int
    name: str
    type: ParticipantType = ParticipantType.participant
    position: int = 0

    def accept(self, visitor):
        return visitor.visit_participant(self)


@dataclass
class Message(DiagramElement):
    id: int
    source_id: int | None
    target_id: int | None
    label: str = ""
    type: MessageType = MessageType.sync
    seq_order: int = 0
    fragment_id: int | None = None
    operand_no: int = 0

    def accept(self, visitor):
        return visitor.visit_message(self)


@dataclass
class Fragment(DiagramElement):
    id: int
    kind: FragmentKind
    guards: list[str] = field(default_factory=list)
    seq_order: int = 0
    children: list[DiagramElement] = field(default_factory=list)

    def add(self, element: DiagramElement) -> None:
        self.children.append(element)

    def accept(self, visitor):
        return visitor.visit_fragment(self)


@dataclass
class Diagram:
    id: int
    name: str
    participants: list[Participant] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)
    fragments: list[Fragment] = field(default_factory=list)

    def participant(self, pid: int | None) -> Participant | None:
        return next((p for p in self.participants if p.id == pid), None)

    def add_participant(self, p: Participant) -> Participant:
        self.participants.append(p)
        return p

    def add_message(self, m: Message) -> Message:
        self.messages.append(m)
        return m

    def add_fragment(self, f: Fragment) -> Fragment:
        self.fragments.append(f)
        return f

    def remove_participant(self, pid: int) -> None:
        """ФТ-04: удаление участника каскадно удаляет его сообщения."""
        self.participants = [p for p in self.participants if p.id != pid]
        self.messages = [m for m in self.messages if pid not in (m.source_id, m.target_id)]

    def ordered_elements(self) -> list[DiagramElement]:
        """Элементы верхнего уровня в порядке seq_order; сообщения фрагментов — внутри фрагментов."""
        frag = {f.id: f for f in self.fragments}
        for f in self.fragments:
            f.children = []
        top: list[tuple[int, DiagramElement]] = []
        for m in sorted(self.messages, key=lambda x: x.seq_order):
            if m.fragment_id in frag:
                frag[m.fragment_id].add(m)
            else:
                top.append((m.seq_order, m))
        top += [(f.seq_order, f) for f in self.fragments]
        return [e for _, e in sorted(top, key=lambda t: t[0])]

    def accept(self, visitor):
        return visitor.visit_diagram(self)
