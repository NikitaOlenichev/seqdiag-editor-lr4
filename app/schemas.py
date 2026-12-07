"""Pydantic-схемы запросов и ответов с проверкой входных данных."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.model import FragmentKind, MessageType, ParticipantType


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _strip_nonempty(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("значение не может быть пустым")
    return v


# ---------- Т1: проекты и диаграммы ----------
class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    _name = field_validator("name")(_strip_nonempty)


class ProjectOut(ORMModel):
    id: int
    name: str


class DiagramIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    _name = field_validator("name")(_strip_nonempty)


class DiagramOut(ORMModel):
    id: int
    project_id: int
    name: str
    updated_at: datetime | None = None


class ParticipantIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    type: ParticipantType = ParticipantType.participant
    position: int = Field(default=0, ge=0)

    @field_validator("name")
    @classmethod
    def name_is_identifier(cls, v: str) -> str:
        v = _strip_nonempty(v)
        if any(c in v for c in '"\n:'):
            raise ValueError("имя участника не должно содержать кавычки, двоеточие и перевод строки")
        return v


class ParticipantOut(ParticipantIn, ORMModel):
    id: int
    diagram_id: int


class MessageIn(BaseModel):
    source_id: int
    target_id: int
    label: str = Field(default="", max_length=300)
    type: MessageType = MessageType.sync
    seq_order: int = Field(default=0, ge=0)
    fragment_id: int | None = None
    operand_no: int = Field(default=0, ge=0)

    @field_validator("label")
    @classmethod
    def single_line(cls, v: str) -> str:
        if "\n" in v:
            raise ValueError("текст сообщения должен быть в одну строку")
        return v.strip()


class MessageOut(MessageIn, ORMModel):
    id: int
    diagram_id: int


class FragmentIn(BaseModel):
    kind: FragmentKind
    guards: list[str] = Field(default_factory=list)
    seq_order: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def alt_needs_branches(self):
        if self.kind == FragmentKind.alt and len(self.guards) < 2:
            raise ValueError("у фрагмента alt должно быть не меньше двух веток (guards)")
        return self


class FragmentOut(FragmentIn, ORMModel):
    id: int
    diagram_id: int


class DiagramFull(DiagramOut):
    participants: list[ParticipantOut] = []
    messages: list[MessageOut] = []
    fragments: list[FragmentOut] = []
