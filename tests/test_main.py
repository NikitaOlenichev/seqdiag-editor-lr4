"""Десять модульных тестов и проверок контрактов без PostgreSQL."""
import pytest
from pydantic import ValidationError

from app.domain.model import Diagram, Fragment, FragmentKind, Message, Participant
from app.domain.plantuml import PlantUmlGenerator, PlantUmlParser
from app.domain.validator import Validator
from app.schemas import FragmentIn, ParticipantIn, ProjectIn


def test_project_name_is_trimmed():
    assert ProjectIn(name="  Проект  ").name == "Проект"


def test_participant_defaults():
    participant = ParticipantIn(name="API")
    assert (participant.type.value, participant.position) == ("participant", 0)


def test_valid_diagram_has_no_issues():
    diagram = Diagram(1, "Проверка", [Participant(1, "A"), Participant(2, "B")], [Message(1, 1, 2, "ping")])
    report = Validator().run_validation(diagram)
    assert not report.has_errors()
    assert report.issues == []


def test_plantuml_roundtrip_preserves_message():
    original = Diagram(1, "Обмен", [Participant(1, "A"), Participant(2, "B")], [Message(1, 1, 2, "ping")])
    text = PlantUmlGenerator().generate_plantuml(original)
    diagram, warnings = PlantUmlParser().parse(text)
    assert warnings == []
    assert [participant.name for participant in diagram.participants] == ["A", "B"]
    message = diagram.messages[0]
    assert (diagram.participant(message.source_id).name, diagram.participant(message.target_id).name) == ("A", "B")
    assert message.label == "ping"


def test_blank_project_name_is_rejected():
    with pytest.raises(ValidationError) as error:
        ProjectIn(name="   ")
    assert error.value.errors()[0]["loc"] == ("name",)


def test_invalid_participant_type_is_rejected():
    with pytest.raises(ValidationError) as error:
        ParticipantIn(name="A", type="invalid")
    assert error.value.errors()[0]["loc"] == ("type",)


def test_duplicate_participant_names_raise_v2():
    diagram = Diagram(1, "Дубликаты", [Participant(1, "Same"), Participant(2, "Same")])
    report = Validator().run_validation(diagram)
    assert report.has_errors()
    assert {issue.element_id for issue in report.issues if issue.rule_code == "V2"} == {1, 2}


def test_participant_name_length_boundary():
    assert ParticipantIn(name="A" * 100).name == "A" * 100
    with pytest.raises(ValidationError) as error:
        ParticipantIn(name="A" * 101)
    assert error.value.errors()[0]["type"] == "string_too_long"


def test_alt_guard_boundary():
    assert FragmentIn(kind=FragmentKind.alt, guards=["ok", "fail"]).guards == ["ok", "fail"]
    with pytest.raises(ValidationError):
        FragmentIn(kind=FragmentKind.alt, guards=["ok"])


def test_validation_handles_500_messages_in_loop():
    diagram = Diagram(
        1, "Цикл", [Participant(1, "A"), Participant(2, "B")],
        [Message(i + 1, 1, 2, "ping", seq_order=i, fragment_id=1) for i in range(500)],
        [Fragment(1, FragmentKind.loop, ["i < 500"])],
    )
    assert len(diagram.messages) == 500
    assert Validator().run_validation(diagram).issues == []
