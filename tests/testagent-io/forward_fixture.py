import importlib
from pathlib import Path

def resolve_symbol(package, symbol):
    return getattr(importlib.import_module(package), symbol)

def relay(package, symbol):
    def wrapped(self, *args, **kwargs):
        return resolve_symbol(package, symbol)(self, *args, **kwargs)
    return wrapped

class Adapter:
    execute = relay("forward_target", "complete")
    def go(self):
        data = Path("forward.txt").read_text()
        return self.execute(data)

class Unrelated:
    def execute(self, data):
        return data
    def go(self):
        return self.execute("nothing")

class Dispatcher:
    def receive(self, which, path):
        handlers = {"file": self.load, "text": self.echo}
        return handlers[which](path)
    def load(self, path):
        return Path(path).read_text()
    def echo(self, text):
        return text
    def run(self):
        import forward_target
        return forward_target.complete(self, self.receive("file", "dispatch.txt"))
