"""Модели SQLAlchemy — сущности ER-модели ЛР№1 и классы ЛР№2."""
from datetime import datetime

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.domain.model import FragmentKind, MessageType, ParticipantType


class ProjectORM(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    versions: Mapped[list] = mapped_column(JSON, default=list)
    diagrams: Mapped[list["DiagramORM"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class DiagramORM(Base):
    __tablename__ = "diagrams"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    project: Mapped[ProjectORM] = relationship(back_populates="diagrams")
    participants: Mapped[list["ParticipantORM"]] = relationship(cascade="all, delete-orphan")
    messages: Mapped[list["MessageORM"]] = relationship(cascade="all, delete-orphan")
    fragments: Mapped[list["FragmentORM"]] = relationship(cascade="all, delete-orphan")


class ParticipantORM(Base):
    __tablename__ = "participants"
    __table_args__ = (UniqueConstraint("diagram_id", "name", name="uq_participant_name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    diagram_id: Mapped[int] = mapped_column(ForeignKey("diagrams.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    type: Mapped[ParticipantType] = mapped_column(Enum(ParticipantType), default=ParticipantType.participant)
    position: Mapped[int] = mapped_column(Integer, default=0)


class MessageORM(Base):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_diagram_order", "diagram_id", "seq_order"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    diagram_id: Mapped[int] = mapped_column(ForeignKey("diagrams.id", ondelete="CASCADE"))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("participants.id", ondelete="CASCADE"), index=True)
    target_id: Mapped[int | None] = mapped_column(ForeignKey("participants.id", ondelete="CASCADE"), index=True)
    fragment_id: Mapped[int | None] = mapped_column(ForeignKey("fragments.id", ondelete="SET NULL"), index=True)
    operand_no: Mapped[int] = mapped_column(Integer, default=0)
    label: Mapped[str] = mapped_column(String(300), default="")
    type: Mapped[MessageType] = mapped_column(Enum(MessageType), default=MessageType.sync)
    seq_order: Mapped[int] = mapped_column(Integer, default=0)


class FragmentORM(Base):
    __tablename__ = "fragments"
    id: Mapped[int] = mapped_column(primary_key=True)
    diagram_id: Mapped[int] = mapped_column(ForeignKey("diagrams.id", ondelete="CASCADE"), index=True)
    kind: Mapped[FragmentKind] = mapped_column(Enum(FragmentKind))
    guards: Mapped[list] = mapped_column(JSON, default=list)
    seq_order: Mapped[int] = mapped_column(Integer, default=0)
