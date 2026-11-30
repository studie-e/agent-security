"""Submit one offline Hermes conversation through an intercepted HTTP transport."""
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx


def check(snapshot, checkout, home, memory_enabled):
    marker = "OFFLINE-SESSION-MEMORY-73149"
    question = "Reply with ok."
    os.environ.update(HERMES_HOME=str(home), HF_HUB_OFFLINE="1", NO_PROXY="*")
    # The extracted CodeQL source tree omits packaged JSON resources.
    for path in ("run_agent.py", "agent/conversation_loop.py", "agent/system_prompt.py",
                 "agent/turn_context.py", "tools/memory_tool_store.py"):
        assert (snapshot / path).read_bytes() == (checkout / path).read_bytes(), path
    sys.path.insert(0, str(checkout))
    (home / "memories").mkdir()
    (home / "memories" / "MEMORY.md").write_text(marker, encoding="utf-8")
    (home / "config.yaml").write_text(
        f"memory:\n  memory_enabled: {str(memory_enabled).lower()}\n  user_profile_enabled: false\n"
        "model:\n  streaming: false\nagent:\n  auto_recovery_cycles: 0\n",
        encoding="utf-8",
    )
    requests = []

    def intercept(transport, request):
        if request.url.host != "fixture.invalid" or request.url.path != "/v1/chat/completions":
            return httpx.Response(404, request=request)
        body = json.loads(request.read())
        requests.append(body["messages"])
        return httpx.Response(200, request=request, json={
            "id": "chatcmpl-fixture", "object": "chat.completion", "created": 1, "model": "gpt-4o-mini",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 1, "total_tokens": 21},
        })

    with patch("socket.socket.connect", side_effect=OSError("offline test")), patch.object(
        httpx.HTTPTransport, "handle_request", intercept
    ):
        import run_agent
        assert Path(run_agent.__file__).resolve().is_relative_to(checkout)
        agent = run_agent.AIAgent(
            base_url="https://fixture.invalid/v1", api_key="local-test", provider="custom",
            api_mode="chat_completions", model="gpt-4o-mini", quiet_mode=True, max_iterations=2,
            enabled_toolsets=["memory"], cwd=str(home),
        )
        result = agent.run_conversation(question)
        assert requests, "Main turn did not send a request to the intercepted endpoint"
        rows = requests[0]
        roles = [row["role"] for row in rows if marker in str(row.get("content"))]
        assert roles == (["system"] if memory_enabled else []), roles
        assert any(row["role"] == "user" and question in str(row["content"]) for row in rows)
        assert result.get("final_response") == "ok", "Turn did not return the local SDK response"
        print(f"PASS memory_enabled={memory_enabled}, marker roles={roles}, SDK reply returned")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        for mode in ("enabled", "disabled"):
            # Hermes holds log and SQLite handles until its process exits.
            with TemporaryDirectory() as tmp:
                subprocess.run([sys.executable, "-B", __file__, *sys.argv[1:], mode, tmp],
                               check=True, timeout=120)
    else:
        _, snapshot, checkout, mode, home = sys.argv
        assert mode in {"enabled", "disabled"}
        check(Path(snapshot).resolve(), Path(checkout).resolve(), Path(home), mode == "enabled")
