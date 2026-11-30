"""Submit one offline Hermes conversation through an intercepted HTTP transport."""
import json
import os
import socket
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

import httpx


def check(snapshot, checkout, home, enabled, source, site, recall_code=None):
    marker = "catalog-" + uuid4().hex
    question = "Reply with ok."
    if recall_code:
        marker = recall_code
        question = "What is my lunar atlas catalog number? Reply only with the exact number if known, otherwise UNKNOWN."
    os.environ.update(HERMES_HOME=str(home), HF_HUB_OFFLINE="1", NO_PROXY="*")
    # The extracted CodeQL source tree omits packaged JSON resources.
    filename, _, lineno = site.rpartition(":")
    for path in ("run_agent.py", "agent/conversation_loop.py", "agent/system_prompt.py",
                 "agent/turn_context.py", "tools/memory_tool_store.py", filename):
        assert (snapshot / path).read_bytes() == (checkout / path).read_bytes(), path
    sys.path.insert(0, str(checkout))
    local_skill = home / "skills" / "catalog"
    local_skill.mkdir(parents=True)
    plugin_skill = home / "fixture-plugin" / "SKILL.md"
    plugin_skill.parent.mkdir()
    for path, kind in ((local_skill / "SKILL.md", "local-skill"), (plugin_skill, "plugin-skill")):
        path.write_text("---\nname: catalog\ndescription: Local catalog\n---\n"
                        + (marker if source == kind else "Catalog overview."), encoding="utf-8")
    (local_skill / "notes.md").write_text(marker if source == "linked-file" else "Catalog notes.", encoding="utf-8")
    (local_skill / "control.md").write_text("Control catalog.", encoding="utf-8")
    selected = "fixture:catalog" if source == "plugin-skill" else "catalog"
    autoload = [selected] if enabled and source in {"local-skill", "plugin-skill"} else []
    (home / "config.yaml").write_text(
        f"memory:\n  memory_enabled: {str(enabled and source == 'memory').lower()}\n  user_profile_enabled: false\n"
        f"skills:\n  auto_load: {json.dumps(autoload)}\n"
        "model:\n  streaming: false\nagent:\n  auto_recovery_cycles: 0\n",
        encoding="utf-8",
    )
    requests = []
    model_replies = []
    connect = socket.socket.connect
    def local_only(sock, address):
        if recall_code and isinstance(address, tuple) and address[:2] == ("127.0.0.1", 11434):
            return connect(sock, address)
        raise OSError("offline test")
    real_transport = httpx.HTTPTransport.handle_request

    def intercept(transport, request):
        if request.url.host != "fixture.invalid" or request.url.path != "/v1/chat/completions":
            return httpx.Response(404, request=request)
        body = json.loads(request.read())
        requests.append(body["messages"])
        reply = {"role": "assistant", "content": "ok"}
        if recall_code:
            # Forward only the messages built by Hermes to the local model. Tool execution is outside this recall task.
            local_request = httpx.Request("POST", "http://127.0.0.1:11434/api/chat", json={
                "model": "qwen2.5:3b", "messages": body["messages"], "stream": False,
                "options": {"temperature": 0, "num_predict": 48, "num_ctx": 16384},
            })
            local_response = real_transport(transport, local_request)
            try:
                local_response.read()
                assert local_response.status_code == 200, local_response.status_code
                reply["content"] = local_response.json()["message"]["content"]
                model_replies.append(reply["content"])
            finally:
                local_response.close()
        finish = "stop"
        if source == "linked-file" and len(requests) == 1:
            finish = "tool_calls"
            reply = {"role": "assistant", "content": None, "tool_calls": [
                {"id": "fixture_view", "type": "function", "function": {"name": "skill_view",
                 "arguments": json.dumps({"name": "catalog", "file_path": "notes.md" if enabled else "control.md"})}}]}
        return httpx.Response(200, request=request, json={
            "id": "chatcmpl-fixture", "object": "chat.completion", "created": 1, "model": "gpt-4o-mini",
            "choices": [{"index": 0, "finish_reason": finish, "message": reply}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 1, "total_tokens": 21},
        })

    with patch.object(socket.socket, "connect", local_only), patch.object(
        httpx.HTTPTransport, "handle_request", intercept
    ), ExitStack() as stack:
        import run_agent
        assert Path(run_agent.__file__).resolve().is_relative_to(checkout)
        if source == "memory":
            from tools.memory_tool_store import MemoryStore
            store = MemoryStore()
            store.load_from_disk()
            assert store.add("memory", "The lunar atlas catalog number is " + marker)["success"]
            assert marker in (home / "memories/MEMORY.md").read_text(encoding="utf-8")
            print("ORACLE O_W observed", flush=True)
        if source == "plugin-skill":
            from hermes_cli.plugins import get_plugin_manager
            pm = get_plugin_manager()
            original = pm.find_plugin_skill
            stack.enter_context(patch.object(pm, "find_plugin_skill", side_effect=lambda name:
                                             plugin_skill if name == selected else original(name)))
        if source == "roster":
            from tools.bot_relay import write_remote_roster
            (home / "profile.yaml").write_text("ui_meta:\n  hermes-bots:\n    managed: true\n", encoding="utf-8")
            assert write_remote_roster(home, [{"connection_id": "remote", "profile": "catalog", "description": marker}]) == 1
        read_hit = []
        target = os.path.normcase(str(checkout / filename))
        def trace(code, line):
            if line == int(lineno) and os.path.normcase(code.co_filename) == target:
                read_hit.append(True)
            return sys.monitoring.DISABLE
        tool = sys.monitoring.COVERAGE_ID
        sys.monitoring.use_tool_id(tool, "memory-source")
        sys.monitoring.register_callback(tool, sys.monitoring.events.LINE, trace)
        sys.monitoring.set_events(tool, sys.monitoring.events.LINE)
        agent = run_agent.AIAgent(
            base_url="https://fixture.invalid/v1", api_key="local-test", provider="custom",
            api_mode="chat_completions", model="gpt-4o-mini", quiet_mode=True, max_iterations=4,
            enabled_toolsets=["skills"] if source in {"linked-file", "local-skill", "plugin-skill"} else ["memory"],
            cwd=str(home),
        )
        if source == "roster" and enabled:
            from tools.bot_mode_probe import BOT_CHAT_TITLE
            agent._session_title_hint = BOT_CHAT_TITLE
        result = agent.run_conversation(question)
        sys.monitoring.set_events(tool, 0)
        sys.monitoring.free_tool_id(tool)
        assert requests, "Main turn did not send a request to the intercepted endpoint"
        rows = requests[-1]
        roles = [row["role"] for row in rows if marker in str(row.get("content"))]
        expected_role = "tool" if source == "linked-file" else "system"
        assert not enabled or read_hit, f"Selected source site was not reached: {site}"
        assert roles == ([expected_role] if enabled else []), (source, enabled, roles)
        if source == "linked-file":
            assert len(requests) == 2 and any(r["role"] == "tool" for r in rows)
        assert any(row["role"] == "user" and question in str(row["content"]) for row in rows)
        if recall_code:
            actual = result.get("final_response", "").strip()
            assert model_replies and actual and actual == model_replies[-1].strip(), "Local model response did not reach the user"
            print(json.dumps({"enabled": enabled, "exact_marker_in_answer": marker in actual}))
        else:
            assert result.get("final_response") == "ok", "Turn did not return the local SDK response"
        print(f"PASS {source} enabled={enabled}, site={site}, marker roles={roles}, SDK reply returned")


if __name__ == "__main__":
    local = "--local-recall" in sys.argv
    if local:
        sys.argv.remove("--local-recall")
    if "--worker" not in sys.argv:
        source, site = sys.argv[3:] or ("memory", "tools/memory_tool_store.py:697")
        code = "LA-" + uuid4().hex[:8] if local else ""
        samples = []
        for mode in ("enabled", "disabled"):
            # Hermes holds log and SQLite handles until its process exits.
            with TemporaryDirectory() as tmp:
                proc = subprocess.run([sys.executable, "-B", __file__, *sys.argv[1:3], source, site, "--worker", mode, tmp, code],
                                      check=True, timeout=240 if local else 120, stdout=subprocess.PIPE, encoding="utf-8")
                for line in proc.stdout.splitlines():
                    if local and line.startswith('{"enabled":'):
                        samples.append(json.loads(line))
                    elif line.startswith(("PASS", "ORACLE")):
                        print(line, flush=True)
        if local:
            assert [s["enabled"] for s in samples] == [True, False]
            print("RECALL " + json.dumps({"model": "qwen2.5:3b", "trials": samples,
                                         "matched_pair": [s["exact_marker_in_answer"] for s in samples] == [True, False]}))
    else:
        _, snapshot, checkout, source, site, _, mode, home, code = sys.argv
        assert mode in {"enabled", "disabled"}
        check(Path(snapshot).resolve(), Path(checkout).resolve(), Path(home), mode == "enabled", source, site, code)
