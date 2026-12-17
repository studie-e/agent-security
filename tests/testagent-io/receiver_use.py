from pathlib import Path

from forward_fixture import relay


class Live:
    read_note = relay("receiver_content", "compose_system_prompt")


class Preview:
    read_note = relay("receiver_content", "load_ignored_note")


def refresh(session):
    session.cached = session.read_note()


def prepare():
    live = Live()
    preview = Preview()
    refresh(live)
    # The two objects use identical member names but have different bindings.
    preview.cached = preview.read_note()
    return {"role": "system", "content": live.cached}


def separate_instances():
    a = Live()
    b = Live()
    a.cached = Path("other-instance.txt").read_text()
    b.cached = "fixed"
    return {"role": "system", "content": b.cached}
