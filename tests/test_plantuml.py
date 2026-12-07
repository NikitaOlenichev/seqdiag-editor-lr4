from app.domain.model import (Diagram, Fragment, FragmentKind, Message, MessageType, Participant,
                              ParticipantType)
from app.domain.plantuml import PlantUmlGenerator, PlantUmlParser


def sample():
    d = Diagram(1, "Вход", participants=[Participant(1, "User", ParticipantType.actor, 0), Participant(2, "API", position=1)])
    d.fragments = [Fragment(5, FragmentKind.alt, ["ok", "error"], seq_order=1)]
    d.messages = [Message(1, 1, 2, "login()", seq_order=0),
                  Message(2, 2, 1, "token", MessageType.reply, 2, fragment_id=5, operand_no=0),
                  Message(3, 2, 1, "401", MessageType.reply, 3, fragment_id=5, operand_no=1)]
    return d


def test_generator_output():
    code = PlantUmlGenerator().generate_plantuml(sample())
    assert code.splitlines() == ["@startuml", "title Вход", 'actor "User" as P1', 'participant "API" as P2',
                                 "P1 -> P2 : login()", "alt ok", "P2 --> P1 : token", "else error",
                                 "P2 --> P1 : 401", "end", "@enduml"]


def test_roundtrip_keeps_elements():
    d1 = sample()
    d2, warnings = PlantUmlParser().parse(PlantUmlGenerator().generate_plantuml(d1))
    assert warnings == []
    assert [p.name for p in d2.participants] == ["User", "API"]
    assert [m.label for m in d2.messages] == ["login()", "token", "401"]
    assert d2.fragments[0].kind == FragmentKind.alt and d2.fragments[0].guards == ["ok", "error"]
    assert [m.operand_no for m in d2.messages] == [0, 0, 1]


def test_parser_warns_on_unknown():
    _, w = PlantUmlParser().parse("@startuml\nA -> B : x\nskinparam foo bar\n@enduml")
    assert len(w) == 1 and "skinparam" in w[0]


def test_parser_rejects_without_markers():
    import pytest
    with pytest.raises(ValueError):
        PlantUmlParser().parse("A -> B")
