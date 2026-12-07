"""Т2: Validator и правила V1–V6 (шаблон Стратегия, ЛР№2)."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.domain.model import Diagram, FragmentKind, MessageType


@dataclass
class ValidationIssue:
    rule_code: str
    severity: str  # "error" | "warning"
    element_id: int | None
    message: str


@dataclass
class ValidationReport:
    diagram_id: int
    issues: list[ValidationIssue] = field(default_factory=list)
    checked_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def generate_report(self) -> "ValidationReport":
        self.issues.sort(key=lambda i: (i.severity != "error", i.rule_code, i.element_id or 0))
        return self

    def has_errors(self) -> bool:
        return any(i.severity == "error" for i in self.issues)


class ValidationRule:
    code = ""
    severity = "error"

    def check(self, d: Diagram) -> list[ValidationIssue]:  # pragma: no cover
        raise NotImplementedError

    def issue(self, element_id, text) -> ValidationIssue:
        return ValidationIssue(self.code, self.severity, element_id, text)


class OrphanMessageRule(ValidationRule):
    code, severity = "V1", "error"

    def check(self, d):
        return [self.issue(m.id, f"сообщение «{m.label}» без источника или получателя")
                for m in d.messages if d.participant(m.source_id) is None or d.participant(m.target_id) is None]


class DuplicateNameRule(ValidationRule):
    code, severity = "V2", "error"

    def check(self, d):
        dup = [n for n, c in Counter(p.name for p in d.participants).items() if c > 1]
        return [self.issue(p.id, f"повторяющееся имя участника «{p.name}»") for p in d.participants if p.name in dup]


class EmptyFragmentRule(ValidationRule):
    code, severity = "V3", "warning"

    def check(self, d):
        used = {m.fragment_id for m in d.messages}
        return [self.issue(f.id, f"фрагмент {f.kind.value} не содержит сообщений") for f in d.fragments if f.id not in used]


class MissingGuardRule(ValidationRule):
    code, severity = "V4", "warning"
    NEED = {FragmentKind.alt, FragmentKind.opt, FragmentKind.loop}

    def check(self, d):
        return [self.issue(f.id, f"фрагмент {f.kind.value} без guard-условия")
                for f in d.fragments if f.kind in self.NEED and not any(g.strip() for g in f.guards)]


class FragmentBoundaryRule(ValidationRule):
    """V5: сообщения одного фрагмента должны идти подряд, без «чужих» сообщений между ними."""
    code, severity = "V5", "error"

    def check(self, d):
        out = []
        order = sorted(d.messages, key=lambda m: m.seq_order)
        for f in d.fragments:
            idx = [i for i, m in enumerate(order) if m.fragment_id == f.id]
            if idx and idx[-1] - idx[0] + 1 != len(idx):
                out.append(self.issue(f.id, f"сообщения пересекают границу фрагмента {f.kind.value}"))
        return out


class DestroyedTargetRule(ValidationRule):
    code, severity = "V6", "error"

    def check(self, d):
        destroyed, out = set(), []
        for m in sorted(d.messages, key=lambda m: m.seq_order):
            if m.source_id in destroyed or (m.target_id in destroyed):
                out.append(self.issue(m.id, f"сообщение «{m.label}» после уничтожения участника"))
            if m.type == MessageType.destroy:
                destroyed.add(m.target_id)
        return out


DEFAULT_RULES: list[ValidationRule] = [OrphanMessageRule(), DuplicateNameRule(), EmptyFragmentRule(),
                                       MissingGuardRule(), FragmentBoundaryRule(), DestroyedTargetRule()]


class Validator:
    def __init__(self, rules: list[ValidationRule] | None = None):
        self.rules = rules if rules is not None else DEFAULT_RULES

    def run_validation(self, d: Diagram) -> ValidationReport:
        report = ValidationReport(d.id)
        for rule in self.rules:
            report.issues.extend(rule.check(d))
        return report.generate_report()
