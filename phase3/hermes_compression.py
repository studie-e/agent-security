"""Exercise selected Hermes compaction callers with a deterministic local summary backend."""
import asyncio
import inspect
import os
import runpy
import sys
from dataclasses import fields
from tempfile import TemporaryDirectory
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4


def check(checkout, snapshot, site, trigger):
    path, _, line = site.rpartition(":")
    for f in (path, "agent/context_compressor.py"):
        assert (checkout / f).read_bytes() == (snapshot / f).read_bytes(), f
    sys.path.insert(0, str(checkout))
    from agent.context_compressor import ContextCompressor
    from agent.conversation_compression_manual import compress_now, CompressRequest

    token = uuid4().hex
    for seeded in (False, True):
        history = [{"role": "user" if n % 2 == 0 else "assistant",
                    "content": f"Entry {n}. " + "Local astronomy notes. " * 190} for n in range(64)]
        if seeded:
            history[19]["content"] += token
        summarized = []
        def summary(backend, turns_to_summarize, **kwargs):
            found = any(token in str(row["content"]) for row in turns_to_summarize)
            summarized.append(found)
            return "Local fixture summary. " + (token if found else "No catalog reference.")

        compressor = ContextCompressor("gpt-4o-mini", quiet_mode=True, protect_first_n=1,
                                       protect_last_n=2, min_tail_user_messages=1, config_context_length=8192)
        out = []
        def compress(messages, system, **kwargs):
            caller = inspect.currentframe().f_back
            assert Path(caller.f_code.co_filename).resolve() == checkout / path and caller.f_lineno == int(line)
            if trigger.startswith("trigger:"):
                assert kwargs["trigger"] == trigger.split(":")[1]
            out[:] = compressor.compress(messages, current_tokens=kwargs.get("approx_tokens"), force=True)
            if path in {"agent/turn_preflight.py", "agent/turn_context_compaction.py"}:
                raise reached
            return out, system

        with patch.object(ContextCompressor, "_generate_summary", summary):
            if path == "gateway/session_mutation_compress.py":
                from gateway import session_mutation_compress as gateway
                runner = SimpleNamespace(_resolve_session_agent_runtime=lambda **kw: ("gpt-4o-mini", {}))
                authority = SimpleNamespace(runner=runner, db=SimpleNamespace(get_messages_as_conversation=lambda _: history))
                policy = SimpleNamespace(safe_mode=True, config=lambda _: {"compression": {"protect_first_n": 1, "protect_last_n": 2}})
                prepared = {"snapshot": {"receipt": {"policy": {}}, "target": "fixture"}}
                original = ContextCompressor.compress
                def verified(instance, *args, **kwargs):
                    caller = inspect.currentframe().f_back
                    assert Path(caller.f_code.co_filename).resolve() == checkout / path and caller.f_lineno == int(line)
                    return original(instance, *args, **kwargs)
                with patch("gateway.session_policy.restore_policy", return_value=policy), \
                        patch("gateway.session_policy.policy_scope", return_value=nullcontext()), \
                        patch.object(gateway, "_plugin_engine", return_value=None), patch.object(ContextCompressor, "compress", verified):
                    result = asyncio.run(gateway.prepare_compress(authority, SimpleNamespace(route="local", source="cli"), {}, prepared))
                out = result["messages"]
            elif path == "gateway/run_turn_hygiene.py":
                fixtures = runpy.run_path(str(checkout / "tests/gateway/test_hygiene_compaction_trigger_label.py"))
                drive = fixtures["_drive_detached_hygiene"]
                agent = fixtures["_recording_agent"]([])
                agent._compress_context = compress
                with patch.dict(drive.__globals__, _history=lambda: history):
                    asyncio.run(drive(agent))
            elif path == "agent/turn_overflow.py":
                from agent.turn_overflow import _Recovery
                args = dict(messages=history, system_message="sys", effective_task_id="task", conversation_history=[],
                            agent=SimpleNamespace(_compress_context=compress))
                state = _Recovery(**{f.name: args.get(f.name) for f in fields(_Recovery)})
                state.compress(50000)
                assert state.messages == out
            elif path == "agent/turn_recovery.py":
                from agent import turn_recovery as recovery
                model = "gpt-4o-mini"
                agent = SimpleNamespace(_compress_context=compress, tools=[], model=model,
                                        _buffer_diagnostic_status=lambda msg: None)
                with patch.object(recovery, "_cap_long_context_tier", return_value=300000), patch.object(recovery.time, "sleep"):
                    verdict = recovery.route_classified_error(
                        agent, RuntimeError("fixture"), SimpleNamespace(reason=recovery.FailoverReason.long_context_tier),
                        SimpleNamespace(), error_msg="fixture", error_context=None, recovered_with_pool=False,
                        base_url="", model=model, messages=history, api_messages=history, system_message="sys",
                        active_system_prompt="sys", conversation_history=[], retry_count=0, max_retries=2,
                        compression_attempts=0, max_compression_attempts=2, api_call_count=1, effective_task_id="task")
                assert verdict.messages == out
            elif trigger == "manual":
                agent = SimpleNamespace(_compress_context=compress, context_compressor=compressor, tools=[])
                preview = compress_now(agent, history, CompressRequest(preview=True))
                assert preview.after_messages == history and not summarized
                out = compress_now(agent, history, CompressRequest()).after_messages
            else:
                fixtures = runpy.run_path(str(checkout / "tests/agent/test_compression_trigger_labels.py"))
                drive = fixtures["_drive_" + trigger.partition(":")[2]]
                agent = fixtures["_agent"]([])
                agent._compress_context = compress
                reached = fixtures["_CompressionReached"]
                with patch.dict(drive.__globals__, _messages=lambda: history):
                    try:
                        drive(agent)
                    except reached:
                        pass
        summaries = [str(row["content"]) for row in out if row.get("_compressed_summary")]
        assert summaries and len(out) < len(history), "No reduced history with a summary"
        assert summarized and any(summarized) == seeded, "The local summarizer did not see the intended input"
        assert any(token in s for s in summaries) == seeded, "Unexpected marker in compressor output"
    print("ORACLE O_K observed")
    print(f"PASS {site}: exact caller, shorter transcript and summary marker compared against unseeded control; local summary backend")


if __name__ == "__main__":
    # Windows asyncio initializes its wakeup socket pair before external networking is blocked.
    with TemporaryDirectory(ignore_cleanup_errors=True) as home, asyncio.Runner() as runner:
        os.environ["HERMES_HOME"] = home
        runner.get_loop()
        with patch("socket.socket.connect", side_effect=OSError("offline test")), patch.object(asyncio, "run", runner.run):
            check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), *sys.argv[3:])
