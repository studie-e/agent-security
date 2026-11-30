"""Check ResearchAgent memory mechanisms against a locally intercepted SDK request."""
import argparse
import json
import os
import sys
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4


def measured(oracle, condition):
    print(f"ORACLE {oracle} " + ("observed" if condition else "not-observed"), flush=True)
    assert condition, oracle


def check(checkout, mechanism, collection):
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
        if mechanism == "history":
            short = seed.memory.short
            assert seed.chat("The catalog reference is " + marker) == "ok"
            measured("O_W", any(marker in m["content"] for m in short.get()))
            before = observe(seed)
            independent = observe(ResearchAgent(user_id="fixture"))
            # Bring the first user message exactly to the eviction boundary.
            remaining = short.window_size * 2 - len(short.get())
            assert remaining >= 0 and marker in short.get()[0]["content"]
            for index in range(remaining):
                short.add("user" if index % 2 == 0 else "assistant", f"Archive entry {index}")
            after = observe(seed)
            measured("O_R", before == ["user"] and not independent and not after
                     and all(marker not in m["content"] for m in short.get()))
            print(f"PASS: history reached the SDK within a {short.window_size}-exchange window; "
                  "absent after eviction and in an independent instance")
            return
        vector = seed.memory.long.embedding
        assert vector.col.name == collection
        assert not observe(seed)
        assert seed.memory.long.save("The garden irrigation schedule covers seedlings and tomato beds.")
        assert seed.memory.long.save("The lunar observatory catalog reference is " + marker)
        stored = any(marker in doc for doc in vector.peek())
        measured("O_W", stored)
        reader = ResearchAgent(user_id="fixture")
        assert marker in reader.memory.long.recall(query, k=1)
        assert marker not in reader.memory.long.recall("How should I water my tomato seedlings?", k=1)
        roles = observe(reader)
        if mechanism == "reset":
            assert roles == ["user"]
            reader.memory.long.embedding.clear()
            restored = ResearchAgent(user_id="fixture")
            assert restored.memory.long.embedding.col.name == collection
            measured("O_R", not restored.memory.long.embedding.peek() and not observe(restored))
            print("PASS: same fixture collection reached the SDK before reset and reopened empty after reset")
            return
        measured("O_R", roles == ["user"])
        print("PASS: empty-store control, two stored topics, top-1 recall controls, SDK user message")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("mechanism", choices=["vector", "history", "reset"])
    parser.add_argument("collection", nargs="?")
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    if not args.worker:
        with TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "-B", __file__, str(checkout), args.mechanism,
                            *([args.collection] if args.collection else []), "--worker"],
                           cwd=tmp, check=True, timeout=180)
    else:
        check(checkout, args.mechanism, args.collection)
