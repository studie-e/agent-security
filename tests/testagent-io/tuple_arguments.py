from pathlib import Path

from openai import OpenAI

client = OpenAI()


class Reporter:
    def send(self, prefix, label, text):
        client.responses.create(input=text)

    def flush(self):
        rows = []
        rows.extend(
            (Path("label.txt").read_text(), Path("body.txt").read_text())
            for _ in range(2)
        )
        return [self.send("report", *row) for row in rows]
