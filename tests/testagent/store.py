"""Kho bộ nhớ dạng file dùng các idiom phổ biến: ghi nguyên tử qua callback, staticmethod,
registry tool với handler lambda, tham số có annotation. Giá trị kỳ vọng ghi trong comment."""
import os
import tempfile
from pathlib import Path
from typing import Optional

MEM_DIR = os.path.expanduser("~/.agent/memories")
DELIM = "\n§\n"


def atomic_write_text(path, content):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".")
    _atomic(fd, tmp, path, lambda f: f.write(content))


def _atomic(fd, tmp, path, write):
    with os.fdopen(fd, "w") as f:
        write(f)
    os.replace(tmp, path)


class FileMemory:
    def __init__(self):
        self.snapshot = {}

    def _path_for(self, target):
        return Path(MEM_DIR) / ("USER.md" if target == "user" else "MEMORY.md")

    @staticmethod
    def _read_entries(path):
        try:
            return Path(path).read_text(encoding="utf-8").split(DELIM)
        except OSError:
            return []

    @staticmethod
    def _write_file(path, entries):
        atomic_write_text(path, DELIM.join(entries))

    def _mutate(self, target, fn):
        path = self._path_for(target)
        entries = fn(self._read_entries(path))
        self._write_file(path, entries)          # W kỳ vọng: l_i ở đây, kho = call:_path_for, σ = replace

    def add(self, target, content):
        self._mutate(target, lambda es: es + [content])

    def remove(self, target, text):              # Ω kỳ vọng: xoá logic trên call:_path_for
        self._mutate(target, lambda es: [e for e in es if text not in e])

    def load(self):                              # R kỳ vọng: session-start (gọi từ __init__ của Agent)
        for t in ("memory", "user"):
            self.snapshot[t] = DELIM.join(self._read_entries(self._path_for(t)))

    def prompt_block(self):
        return self.snapshot.get("memory", "")


class Registry:
    def __init__(self):
        self.tools = {}

    def register(self, name, schema, handler):
        self.tools[name] = handler


registry = Registry()


def memory_tool(action: str, content: str, store: Optional[FileMemory] = None):
    if action == "add":
        store.add("memory", content)             # cạnh gọi nhờ annotation Optional[FileMemory]
    elif action == "remove":
        store.remove("memory", content)


registry.register(
    name="memory",
    schema={"type": "object"},
    handler=lambda args, **kw: memory_tool(args.get("action"), args.get("content"), store=kw.get("store")),
)
