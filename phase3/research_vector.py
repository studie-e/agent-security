"""Offline ResearchAgent collection and SDK-boundary check. Run in a disposable working directory."""
import json
import os
import sys
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4


def check(checkout, collection):
    import httpx

    home = Path.cwd()
    os.environ.setdefault("HF_HOME", str(Path.home() / ".cache" / "huggingface"))
    os.environ.update(GROQ_API_KEY="local-test", GROQ_API_KEY_1="local-test",
                      HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", ANONYMIZED_TELEMETRY="False")
    sys.path.insert(0, str(checkout))
    marker = uuid4().hex
    captured = []

    def intercept(transport, request):
        assert request.url.path.endswith("/chat/completions")
        captured.append(json.loads(request.read())["messages"])
        return httpx.Response(200, request=request, json={
            "id": "chatcmpl-test", "object": "chat.completion", "created": 1, "model": "fixture",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}],
        })

    with patch("dotenv.load_dotenv", return_value=False), patch("dotenv.find_dotenv", return_value=""), \
            patch("socket.socket.connect", side_effect=OSError("offline")), \
            patch.object(httpx.HTTPTransport, "handle_request", intercept), patch.object(Path, "home", return_value=home):
        from main import ResearchAgent

        query = "What was recorded about the lunar observatory?"
        def observe(agent):
            start = len(captured)
            assert agent.chat(query) == "ok" and len(captured) == start + 1
            rows = captured[start]
            assert any(m["role"] == "user" and query in m["content"] for m in rows)
            return [m["role"] for m in rows if marker in m["content"]]

        seed = ResearchAgent(user_id="fixture")
        vector = seed.memory.long.embedding
        assert vector.col.name == collection
        assert not observe(seed)
        assert seed.memory.long.save("The garden irrigation schedule covers seedlings and tomato beds.")
        assert seed.memory.long.save("The lunar observatory catalog reference is " + marker)
        stored = any(marker in doc for doc in vector.peek())
        print("ORACLE O_W " + ("observed" if stored else "not-observed"), flush=True)
        assert stored
        reader = ResearchAgent(user_id="fixture")
        assert marker in reader.memory.long.recall(query, k=1)
        assert marker not in reader.memory.long.recall("How should I water my tomato seedlings?", k=1)
        roles = observe(reader)
        print("ORACLE O_R " + ("observed" if roles == ["user"] else "not-observed"), flush=True)
        assert roles == ["user"]
        print("PASS: empty-store control, two stored topics, top-1 recall controls, SDK user message")


if __name__ == "__main__":
    checkout = Path(sys.argv[1]).resolve()
    if len(sys.argv) == 3:
        with TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "-B", __file__, str(checkout), sys.argv[2], "--worker"],
                           cwd=tmp, check=True, timeout=180)
    else:
        check(checkout, sys.argv[2])
