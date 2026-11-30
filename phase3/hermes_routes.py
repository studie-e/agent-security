"""Hermes compression routing checks from the source checkout, bound to a verified CSV call site."""
import os
import sys
from pathlib import Path

AUTO = "tests/agent/test_compression_trigger_labels.py::test_automatic_caller_passes_its_trigger_label"
HYGIENE = "tests/gateway/test_hygiene_compaction_trigger_label.py::test_gateway_hygiene_caller_passes_its_trigger_label"
OVERFLOW = "tests/agent/test_overflow_overhead_aware_tokens.py::test_overflow_recovery_compresses_with_tool_overhead_counted"
ROUTES = {
    ("agent/turn_preflight.py", "run_preflight_compression"): AUTO + "[pre_api]",
    ("agent/turn_preflight.py", "compress_after_tool_results"): AUTO + "[post_tool]",
    ("agent/turn_context_compaction.py", "_idle_compaction"): AUTO + "[idle]",
    ("agent/turn_context_compaction.py", "_run_preflight_passes"): AUTO + "[turn_start_threshold]",
    ("agent/turn_context_compaction.py", "_engine_preflight_maintenance"): AUTO + "[engine_preflight]",
    ("agent/turn_overflow.py", "compress"): OVERFLOW,
    ("agent/turn_recovery.py", "route_classified_error"): OVERFLOW,
    ("gateway/run.py", "lambda"): HYGIENE + "[codex_live_agent]",
    ("gateway/run_turn_hygiene.py", "lambda"): HYGIENE + "[detached_agent]",
    ("gateway/slash_commands_session.py", "lambda"):
        "tests/gateway/test_codex_hygiene_compaction.py::test_manual_compress_routes_to_live_thread",
    ("agent/conversation_compression_codex.py", "_compress_context_via_codex_app_server"):
        "tests/agent/test_codex_app_server_compaction.py::test_successful_codex_compaction_arms_no_cooldown",
}


def check(checkout, snapshot, site, function):
    import pytest
    filename, _, line = site.rpartition(":")
    source = checkout / filename
    assert source.read_bytes() == (snapshot / filename).read_bytes(), filename
    node = ROUTES[filename, function]
    sys.path.insert(0, str(checkout))
    os.chdir(checkout)
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    os.environ.pop("PYTEST_ADDOPTS", None)
    reached = set()
    passed = set()
    current = []
    target = os.path.normcase(str(source))
    line = int(line)

    class Reports:
        def pytest_runtest_setup(self, item):
            current[:] = [item.nodeid]

        def pytest_runtest_logreport(self, report):
            if report.when == "call" and report.passed:
                passed.add(report.nodeid)

    def trace(code, lineno):
        if lineno == line and os.path.normcase(code.co_filename) == target:
            reached.update(current)
            return None
        return sys.monitoring.DISABLE

    tool = sys.monitoring.COVERAGE_ID
    sys.monitoring.use_tool_id(tool, "phase3-selected-site")
    sys.monitoring.register_callback(tool, sys.monitoring.events.LINE, trace)
    sys.monitoring.set_events(tool, sys.monitoring.events.LINE)
    try:
        status = pytest.main(["-q", "-o", "addopts=", "-p", "no:cacheprovider", node], plugins=[Reports()])
    finally:
        sys.monitoring.set_events(tool, 0)
        sys.monitoring.free_tool_id(tool)
    assert status == 0 and reached & passed, f"{site}: no passing check at selected call; pytest status {status}"
    print(f"PASS route {site} executed during {', '.join(sorted(reached & passed))}")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), *sys.argv[3:])
