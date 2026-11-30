from pathlib import Path


def compose_system_prompt(owner):
    return Path("forwarded-note.txt").read_text()


def load_ignored_note(owner):
    return Path("unused-note.txt").read_text()
