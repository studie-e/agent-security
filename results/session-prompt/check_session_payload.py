"""Exercise the Hermes snapshot with temporary memory files and no network access."""
import argparse
import os
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch


def check(snapshot, dependencies, home):
    os.environ["HERMES_HOME"] = str(home)
    sys.path[:0] = [str(snapshot), str(dependencies)]
    from agent import conversation_loop, credits_tracker, lazy_forward, system_prompt, turn_context
    from tools import memory_tool, memory_tool_store

    for module in (conversation_loop, lazy_forward, system_prompt, turn_context, memory_tool_store):
        assert Path(module.__file__).resolve().is_relative_to(snapshot), module.__file__

    class Session(Mock):
        _build_system_prompt = lazy_forward.forward("agent.system_prompt", "build_system_prompt")

    marker, changed, profile = "SAMPLE-MEMORY-4017", "SAMPLE-REPLACED-5816", "SAMPLE-PROFILE-9731"
    memory = home / "MEMORY.md"
    memory.write_text(marker, encoding="utf-8")
    (home / "USER.md").write_text(profile, encoding="utf-8")
    agent = Session(_memory_store=memory_tool_store.MemoryStore(), _memory_manager=None,
                    _memory_enabled=True, _user_profile_enabled=False, _session_db=None,
                    _persist_disabled=True, tools=[], valid_tool_names=set(), context_compressor=None,
                    session_id="fixture", model="fixture", ephemeral_system_prompt="",
                    _current_turn_timestamp=0)
    agent._should_sanitize_tool_calls.return_value = False

    with ExitStack() as stack:
        def stub(module, name, value):
            stack.enter_context(patch.object(module, name, return_value=value))

        stub(memory_tool, "get_memory_dir", home)
        from tools import hosted_tool_policy
        stub(hosted_tool_policy, "host_feature_enabled", True)
        for name, value in {
            "_identity_parts": ([], False), "_guidance_parts": [], "_skills_prompt": "",
            "_alibaba_identity_part": [], "_auto_load_parts": [], "_coding_parts": ([], [], []),
            "_post_workspace_parts": [], "_context_files_part": [], "_active_profile_line": "",
            "_timestamp_line": "", "_frozen_plugin_prompt_sections": (),
        }.items():
            stub(system_prompt, name, value)
        stub(system_prompt._pb, "build_environment_hints", "")
        stub(credits_tracker, "seed_credits_at_session_start", None)
        stub(conversation_loop, "_restore_pinned_tools", [])
        for name in ("stage_surface_switch_note", "stamp_prompt_epoch",
                     "requested_epoch", "_persist_system_prompt"):
            stub(conversation_loop, name, None)

        def payload():
            conversation_loop._restore_or_build_system_prompt(agent, None, [])
            rows, effective = turn_context.build_api_messages(
                agent, [{"role": "user", "content": "hello"}], current_turn_user_idx=None,
                ext_prefetch_cache=None, plugin_user_context=None, moa_config=None,
                active_system_prompt=agent._cached_system_prompt,
            )
            system, = [r["content"] for r in rows if r["role"] == "system"]
            assert effective == system == agent._cached_system_prompt
            assert [r["content"] for r in rows if r["role"] == "user"] == ["hello"]
            return system

        agent._memory_store.load_from_disk()
        memory.write_text(changed, encoding="utf-8")
        prompt = payload()
        assert marker in prompt and changed not in prompt and profile not in prompt
        system_prompt.invalidate_system_prompt(agent)
        assert agent._cached_system_prompt is None
        prompt = payload()
        assert changed in prompt and marker not in prompt and profile not in prompt
        agent._memory_enabled = False
        prompt = payload()
        assert changed not in prompt and marker not in prompt and profile not in prompt
        print("PASS: cached file marker in system role, invalidate_system_prompt reloaded changed data, disabled target absent")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("dependencies", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp, patch("socket.socket.connect", side_effect=AssertionError("offline test")):
        check(args.snapshot.resolve(), args.dependencies.resolve(), Path(tmp))
