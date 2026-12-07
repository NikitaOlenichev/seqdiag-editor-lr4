from app.domain.model import Diagram, Fragment, FragmentKind, Message, MessageType, Participant
from app.domain.validator import Validator


def base():
    return Diagram(1, "d", participants=[Participant(1, "User"), Participant(2, "API")])


def codes(d):
    return sorted(i.rule_code for i in Validator().run_validation(d).issues)


def test_correct_diagram_has_no_issues():
    d = base()
    d.messages = [Message(1, 1, 2, "login()", seq_order=0), Message(2, 2, 1, "ok", MessageType.reply, 1)]
    assert codes(d) == []


def test_v1_orphan_message():
    d = base()
    d.messages = [Message(1, 1, 99, "x")]
    assert codes(d) == ["V1"]


def test_v2_duplicate_names():
    d = base()
    d.participants.append(Participant(3, "User"))
    assert codes(d) == ["V2", "V2"]


def test_v3_v4_empty_fragment_without_guard():
    d = base()
    d.fragments = [Fragment(10, FragmentKind.opt)]
    assert codes(d) == ["V3", "V4"]


def test_v5_message_crosses_fragment():
    d = base()
    d.fragments = [Fragment(10, FragmentKind.loop, ["i < 3"])]
    d.messages = [Message(1, 1, 2, "a", seq_order=0, fragment_id=10), Message(2, 1, 2, "b", seq_order=1),
                  Message(3, 1, 2, "c", seq_order=2, fragment_id=10)]
    assert codes(d) == ["V5"]


def test_v6_message_after_destroy():
    d = base()
    d.messages = [Message(1, 1, 2, "bye", MessageType.destroy, 0), Message(2, 1, 2, "ping", seq_order=1)]
    assert codes(d) == ["V6"]


def test_errors_first_in_report():
    d = base()
    d.fragments = [Fragment(10, FragmentKind.opt)]
    d.messages = [Message(1, 1, 99, "x")]
    r = Validator().run_validation(d)
    assert r.has_errors() and r.issues[0].severity == "error"
