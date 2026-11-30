"""Check persisted entries and the selected Hermes write site through the public memory tool."""
import json
import asyncio
import os
import sys
import threading
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


def check(checkout, snapshot, site, mode, home, runner):
    os.environ["HERMES_HOME"] = str(home)
    sys.path[:0] = [str(snapshot), str(checkout)]
    filename, line = site.rsplit(":", 1)
    files = {filename, "tools/memory_tool.py"}
    if mode.startswith("journey-"):
        files.update({"agent/learning_mutations.py", "agent/learning_graph.py", "hermes_cli/journey.py",
                      "hermes_cli/web_routers/status.py"})
    for name in files:
        assert (snapshot / name).read_bytes() == (checkout / name).read_bytes(), name
    from tools.memory_tool import MemoryStore, get_memory_dir, memory_tool
    assert get_memory_dir().resolve().is_relative_to(home)
    store = MemoryStore()
    def call(**args):
        result = json.loads(memory_tool(store=store, **args))
        assert result.get("success") and not result.get("staged"), result

    data = get_memory_dir() / "MEMORY.md"
    call(action="add", content="Catalog guard entry")
    call(action="add", content="Catalog blue label")
    previous = data.read_text(encoding="utf-8")
    assert "Catalog blue label" in previous and "Catalog guard entry" in previous
    op = mode.removeprefix("batch-")
    args = {"action": op}
    if op in {"patch", "remove"}:
        args["old_text"] = "blue"
    if op == "add":
        args["content"] = "Catalog green label"
    if op == "patch":
        args["content"] = "green"
    target = str((snapshot / filename).resolve())
    reached = []
    def trace(frame, event, arg):
        if frame.f_code.co_filename == target and event == "line" and frame.f_lineno == int(line):
            reached.append(True)
        return trace if frame.f_code.co_filename == target else None
    def journey():
        from agent.learning_graph import memory_fingerprint
        node = "memory:memory:1:" + memory_fingerprint("Catalog blue label")
        if mode == "journey-cli":
            from hermes_cli import journey as cli
            with patch.object(cli, "_open_in_editor", return_value="Catalog green label"):
                assert cli._cmd_edit(Namespace(node=node)) == 0
        else:
            from hermes_cli.web_routers.status import LearningNodeEdit, update_learning_node
            result = runner.run(update_learning_node(LearningNodeEdit(id=node, content="Catalog green label")))
            assert result["ok"], result

    threading.settrace(trace)
    sys.settrace(trace)
    try:
        if mode.startswith("journey-"):
            journey()
        elif mode.startswith("batch-"):
            call(operations=[args, {"action": "add", "content": "Second batch item"}])
        else:
            call(**args)
    finally:
        sys.settrace(None)
        threading.settrace(None)
    after = data.read_text(encoding="utf-8")
    expected = ["Catalog guard entry"]
    if op == "add":
        expected.append("Catalog blue label")
    if op != "remove":
        expected.append("Catalog green label")
    if mode.startswith("batch-"):
        expected.append("Second batch item")
    restored = MemoryStore()
    restored.load_from_disk()
    assert reached and previous != after and restored.memory_entries == expected, (reached, restored.memory_entries)
    print("ORACLE O_W observed")
    print(f"PASS {mode}: public API reached {site}; reopened store exactly matched {len(expected)} expected entries")


if __name__ == "__main__":
    checkout, snapshot, site, mode = sys.argv[1:]
    with TemporaryDirectory() as tmp, asyncio.Runner() as runner:
        with patch("socket.socket.connect", side_effect=AssertionError("offline")):
            check(Path(checkout).resolve(), Path(snapshot).resolve(), site, mode, Path(tmp).resolve(), runner)
