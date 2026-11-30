from openai import OpenAI
from pathlib import Path

model = OpenAI()


def relay(path):
    return Path(path).read_text()


def consume_inside(path):
    content = relay(path)
    model.responses.create(input=content)
    return "finished"


def discard(path):
    Path(path).read_text()
    return "fixed"


def run():
    consume_inside("consumed.txt")
    model.responses.create(input=discard("discarded.txt"))
    model.responses.create(input=relay("forwarded.txt"))
    relay("unused.txt")
