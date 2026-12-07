"""Т3: PlantUmlGenerator (шаблон Посетитель) и PlantUmlParser."""
from __future__ import annotations

import re

from app.domain.model import (Diagram, Fragment, FragmentKind, Message, MessageType, Participant,
                              ParticipantType)

ARROW = {MessageType.sync: "->", MessageType.async_: "->>", MessageType.reply: "-->",
         MessageType.create: "->", MessageType.destroy: "->"}


class DiagramVisitor:
    def visit_diagram(self, d): ...
    def visit_participant(self, p): ...
    def visit_message(self, m): ...
    def visit_fragment(self, f): ...


class PlantUmlGenerator(DiagramVisitor):
    def __init__(self):
        self.lines: list[str] = []
        self.diagram: Diagram | None = None

    def generate_plantuml(self, d: Diagram) -> str:
        self.lines = []
        d.accept(self)
        return "\n".join(self.lines) + "\n"

    def visit_diagram(self, d):
        self.diagram = d
        self.lines.append("@startuml")
        self.lines.append(f"title {d.name}")
        for p in sorted(d.participants, key=lambda x: x.position):
            p.accept(self)
        for e in d.ordered_elements():
            e.accept(self)
        self.lines.append("@enduml")

    def visit_participant(self, p):
        self.lines.append(f'{p.type.value} "{p.name}" as P{p.id}')

    def visit_message(self, m):
        if m.type == MessageType.create:
            self.lines.append(f"create P{m.target_id}")
        label = f" : {m.label}" if m.label else ""
        self.lines.append(f"P{m.source_id} {ARROW[m.type]} P{m.target_id}{label}")
        if m.type == MessageType.destroy:
            self.lines.append(f"destroy P{m.target_id}")

    def visit_fragment(self, f):
        guards = f.guards or [""]
        by_operand: dict[int, list] = {}
        for c in f.children:
            by_operand.setdefault(getattr(c, "operand_no", 0), []).append(c)
        for i, guard in enumerate(guards):
            head = f.kind.value if i == 0 else "else"
            self.lines.append(f"{head} {guard}".rstrip())
            for c in by_operand.get(i, []):
                c.accept(self)
        self.lines.append("end")


_PART = re.compile(r'^(actor|participant|boundary|control|entity|database)\s+(?:"([^"]+)"|(\S+))(?:\s+as\s+(\S+))?$')
_MSG = re.compile(r"^(\S+)\s*(-->|->>|->)\s*(\S+?)\s*(?::\s*(.*))?$")
_FRAG = re.compile(r"^(alt|opt|loop|par|break|critical)\b\s*(.*)$")


class PlantUmlParser:
    """Разбирает подмножество PlantUML, которое формирует генератор; прочее — в предупреждения."""

    def parse(self, code: str, diagram_id: int = 0) -> tuple[Diagram, list[str]]:
        d = Diagram(diagram_id, "Импорт")
        warnings: list[str] = []
        alias: dict[str, int] = {}
        stack: list[Fragment] = []
        operand: list[int] = []
        seq = 0
        lines = [line.strip() for line in code.strip().splitlines()]
        if not lines or lines[0] != "@startuml" or lines[-1] != "@enduml":
            raise ValueError("код должен начинаться с @startuml и заканчиваться @enduml")

        def pid(name: str) -> int:
            if name not in alias:
                alias[name] = len(alias) + 1
                d.add_participant(Participant(alias[name], name, ParticipantType.participant, len(alias) - 1))
            return alias[name]

        for n, line in enumerate(lines[1:-1], start=2):
            if not line or line.startswith("'"):
                continue
            if line.startswith("title "):
                d.name = line[6:].strip()
            elif m := _PART.match(line):
                kind, quoted, plain, al = m.groups()
                name = quoted or plain
                key = al or name
                alias[key] = len(alias) + 1
                d.add_participant(Participant(alias[key], name, ParticipantType(kind), len(alias) - 1))
            elif m := _FRAG.match(line):
                f = Fragment(len(d.fragments) + 1, FragmentKind(m.group(1)), [m.group(2).strip()], seq)
                d.add_fragment(f)
                stack.append(f)
                operand.append(0)
                seq += 1
            elif line.startswith("else") and stack:
                stack[-1].guards.append(line[4:].strip())
                operand[-1] += 1
            elif line == "end" and stack:
                stack.pop()
                operand.pop()
            elif line.startswith(("create ", "activate ", "deactivate ")):
                continue
            elif line.startswith("destroy ") and d.messages:
                d.messages[-1].type = MessageType.destroy
            elif m := _MSG.match(line):
                src, arrow, dst, label = m.groups()
                t = {"->": MessageType.sync, "->>": MessageType.async_, "-->": MessageType.reply}[arrow]
                d.add_message(Message(len(d.messages) + 1, pid(src), pid(dst), (label or "").strip(), t, seq,
                                      stack[-1].id if stack else None, operand[-1] if operand else 0))
                seq += 1
            else:
                warnings.append(f"строка {n}: конструкция не поддерживается — «{line}»")
        if stack:
            warnings.append("незакрытый фрагмент: отсутствует end")
        return d, warnings
