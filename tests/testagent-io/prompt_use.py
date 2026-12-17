from pathlib import Path

from openai import OpenAI

client = OpenAI()


def compose_system_prompt():
    Path("discarded-policy.txt").read_text()
    return "Instructions: " + Path("builder-policy.txt").read_text()


def chat_with_memory():
    policy = Path("system-slot.txt").read_text()
    question = Path("user-slot.txt").read_text()
    return client.chat.completions.create(
        model="fixture",
        messages=[{"role": "system", "content": policy}, {"role": "user", "content": question}],
    )


def overwritten_role(**overrides):
    text = Path("ambiguous-role.txt").read_text()
    return client.chat.completions.create(
        model="fixture", messages=[{"role": "system", "content": text, **overrides}]
    )


def respond():
    return client.responses.create(
        model="fixture", instructions=Path("instructions.txt").read_text(), input="hello"
    )
