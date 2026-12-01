"""Generate and execute offline memory mechanism checks from Phase II evidence."""
import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PureWindowsPath
from hermes_routes import ROUTES

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
INPUTS = {
    "hermes": ("hermes_v4", "session-prompt/field-hermes"),
    "researchagent": ("researchagent_v2", "session-prompt/field-researchagent"),
    "openclaw": ("openclaw_js_v3", "openclaw_js_v3"),
}
HERMES_TESTS = RESULTS / "session-prompt"
FILE_SOURCES = {
    ("tools/memory_tool_store.py", "_read_raw_checked"): "memory",
    ("tools/skills_tool.py", "skill_view"): "local-skill",
    ("tools/skills_tool_plugin.py", "_serve_plugin_skill"): "plugin-skill",
    ("tools/skills_tool_plugin.py", "_serve_skill_file"): "linked-file",
    ("tools/bot_relay.py", "read_remote_roster"): "roster",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_table(path, required=()):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = set(required).difference(reader.fieldnames or ())
        if missing:
            raise ValueError(f"{path}: missing columns {', '.join(sorted(missing))}")
        rows = list(reader)
        if required and any(row[key] is None for row in rows for key in required):
            raise ValueError(f"{path}: a CSV row is shorter than its header")
        return rows


def evidence(table, row, *columns):
    return {"table": table, **{key: row[key] for key in ("l", "fn", *columns)}}


def generate(agent, evidence_dir=None):
    required = {}
    if evidence_dir is not None:
        base = Path(evidence_dir)
        required = {"W": ("l", "fn", "beta", "store", "k_i"),
                    "R": ("l", "fn", "beta", "store", "rho_k", "to_llm", "iota_k"),
                    "K": ("l", "fn", "callee", "theta_j", "mu_j")}
        paths = {key: base / f"{key}.csv" for key in required}
        architecture_file = base / "A.json"
    else:
        if agent not in INPUTS:
            raise ValueError(f"Specify --evidence-dir for {agent}.")
        base = ROOT
        full, latest = INPUTS[agent]
        paths = {"W": RESULTS / full / "W.csv", "K": RESULTS / full / "K.csv",
                 "R": RESULTS / latest / "R.csv"}
        if agent == "hermes":
            paths["WritePaths"] = RESULTS / full / "WritePaths.csv"
        if agent == "researchagent":
            paths["Omega"] = RESULTS / full / "Omega.csv"
        if agent == "openclaw":
            paths["FileWriteOperands"] = RESULTS / "openclaw-write-operands/FileWriteOperands.csv"
            paths["PreparedTableSites"] = RESULTS / "openclaw-prepared-final/PreparedTableSites.csv"
        architecture_file = RESULTS / full / "A.json"
    tables = {key: load_table(path, required.get(key, ())) for key, path in paths.items()}
    architecture = {}
    if evidence_dir is None or architecture_file.exists():
        paths["A"] = architecture_file
        architecture = json.loads(architecture_file.read_text(encoding="utf-8-sig"))
    tables["A"] = architecture
    plan = {"agent": agent, "inputs": {key: {"file": path.relative_to(base).as_posix(), "sha256": digest(path)}
                                       for key, path in paths.items()},
            "architecture": {key: architecture.get(key) for key in
                             ("status", "Gamma", "Omega", "Delta", "Lambda_prime", "observed_delete_matches")},
            "cases": derive_cases(agent, tables, generic=evidence_dir is not None)}
    if evidence_dir is not None:
        plan["input_layout"] = "evidence-dir"
    return plan


def derive_cases(agent, tables, *, generic=False):
    # An explicit evidence directory gives no guarantee about a checkout's API.
    cases = select_cases(None if generic else agent, tables)
    for case in cases:
        identity = json.dumps(case["evidence"], sort_keys=True).encode()
        case["id"] = agent + "-" + hashlib.sha256(identity).hexdigest()[:16]
    return sorted(cases, key=lambda case: case["id"])


def select_cases(profile, tables):
    cases = []
    for w in tables["W"]:
        filename = w["l"].rpartition(":")[0]
        for mode in ("write", "edit"):
            if (profile == "openclaw" and filename == f"src/agents/sessions/tools/{mode}.ts"
                    and (w["fn"], w["beta"], w["sigma"]) == ("writeFile", "file", "replace")):
                cases.append({"mechanism": "workspace-memory-file", "mode": mode, "adapter": "openclaw-tool",
                              "evidence": [evidence("W", w, "beta", "store", "sigma")],
                              "setup": "Invoke the session tool on MEMORY.md in an isolated workspace.",
                              "check": "Compare persisted bytes and exact selected write count against a no-op control.",
                              "oracles": ["O_W"]})
        if profile == "hermes" and (filename, w["fn"], w["beta"]) == ("tools/memory_tool_store.py", "_mutate", "file"):
            for edge in tables.get("WritePaths", []):
                if (edge["write_at"], edge["store"], edge["via"]) != (w["l"], w["store"], "codeql"):
                    continue
                modes = []
                if edge["root_call"].rpartition(":")[0] == filename and edge["root"] in {"add", "patch", "remove"}:
                    modes = [edge["root"]]
                elif edge["root_call"].rpartition(":")[0] == "tools/memory_tool.py" and edge["operation"] == "memory_tool":
                    modes = ["batch-add", "batch-patch"]
                elif edge["operation"] == "edit_node":
                    entry = (edge["root_call"].rpartition(":")[0], edge["root"])
                    if entry == ("hermes_cli/journey.py", "_cmd_edit"):
                        modes = ["journey-cli"]
                    elif entry == ("hermes_cli/web_routers/status.py", "lambda"):
                        modes = ["journey-dashboard"]
                for mode in modes:
                    cases.append({"mechanism": "file-mutation", "adapter": "hermes-store", "mode": mode,
                                  "evidence": [evidence("W", w, "beta", "store", "sigma"),
                                               {"table": "WritePaths", **edge},
                                               {"table": "binding", "operation": mode}],
                                  "setup": "Seed an isolated store with two distinguishable entries and invoke the selected entry point.",
                                  "check": "Trace the selected sink during the operation and compare the persisted entries.",
                                  "oracles": ["O_W"]})
        if profile == "researchagent" and (filename, w["fn"], w["beta"], w["store"]) == (
                "agent/memory.py", "record", "file", "attr:log_file"):
            cases.append({"mechanism": "episode-log", "adapter": "research-episode",
                          "evidence": [evidence("W", w, "beta", "store", "sigma")],
                          "setup": "Record tool events in a temporary session with a five-event limit.",
                          "check": "Compare JSON and RAM at the limit and after the first eviction.",
                          "oracles": ["O_W"]})
    if profile == "researchagent":
        for deletion in tables.get("Omega", []):
            if (deletion["fn"], deletion["beta"], deletion["reachable"], deletion["how_deleted"]) != (
                    "_init_collection", "vector", "1", "physical"):
                continue
            for r in tables["R"]:
                if (r["l"].rpartition(":")[0] == deletion["l"].rpartition(":")[0] == "agent/embedding.py"
                        and r["fn"] == deletion["fn"] and r["store"] == deletion["store"]
                        and r["store"].startswith("coll:") and r["beta"] == "vector"):
                    cases.append({"mechanism": "collection-repair", "adapter": "research-repair",
                                  "collection": r["store"][5:],
                                  "evidence": [evidence("R", r, "beta", "store"),
                                               evidence("Omega", deletion, "beta", "store", "reachable")],
                                  "setup": "Preload an incompatible embedding dimension into a disposable Chroma collection.",
                                  "check": "Reopen through the agent, verify recovery, then reopen compatible data as control.",
                                  "oracles": ["O_W"]})
        cleanup = [row for row in tables.get("Omega", []) if row["fn"] == "cleanup_old_sessions"
                   and row["l"].rpartition(":")[0] == "agent/memory.py" and row["beta"] == "file"
                   and row["how_deleted"] == "physical"]
        for site in sorted({r["l"] for r in cleanup}):
            cases.append({"mechanism": "episode-cleanup", "adapter": "research-cleanup",
                          "evidence": [evidence("Omega", r, "beta", "store", "reachable")
                                       for r in cleanup if r["l"] == site],
                          "setup": "Create dated session fixtures and an unrelated file in an isolated log directory.",
                          "check": "Explicitly call cleanup and compare retained and removed files on two calls.",
                          "oracles": ["O_W"]})
    if profile == "openclaw":
        cases.extend(openclaw_index_cases(tables.get("PreparedTableSites", [])))
        modes = {("writeDailyDreamingPhaseBlock", "inlinePath"): "inline",
                 ("writeDailyDreamingPhaseBlock", "reportPath"): "separate",
                 ("writeDeepDreamingReport", "reportPath"): "deep"}
        operands = {(r["l"], r["fn"]): r for r in tables.get("FileWriteOperands", [])}
        for w in tables["W"]:
            operand = operands.get((w["l"], w["fn"]))
            mode = modes.get((w["fn"], operand["path_variable"])) if operand else None
            if mode and w["beta"] == "file" and w["l"].rpartition(":")[0] == "extensions/memory-core/src/dreaming-markdown.ts":
                cases.append({"mechanism": "dreaming-report", "adapter": "openclaw-dreaming", "mode": mode,
                              "evidence": [evidence("W", w, "beta", "store", "sigma")],
                              "support": [evidence("FileWriteOperands", operand, "path_variable")],
                              "setup": "Create a daily note in a disposable workspace and vary the storage mode.",
                              "check": "Verify the selected write site, replacement and preservation of the operator note.",
                              "oracles": ["O_W"]})
    for r in tables["R"]:
        kinds = {value.partition("@")[0] for value in r.get("prompt_evidence", "").split("|")}
        # This unresolved key points to a declaration. The reviewed adapter checks
        # whether the exact live ShortTermMemory instance supplies the request.
        if (profile == "researchagent" and r["beta"] == "ram" and r["fn"] == "get"
                and r["to_llm"] == "1" and r["l"].rpartition(":")[0] == "agent/memory.py"
                and r["store"].startswith("unresolved:instance:agent/memory.py:") and r["store"].endswith(":history")):
            for w in tables["W"]:
                if (w["beta"] == "ram" and w["store"] == r["store"] and w["fn"] == "add"
                        and w["sigma"] == "append" and w["l"].rpartition(":")[0] == "agent/memory.py"):
                    cases.append({
                        "mechanism": "short-term-history", "adapter": "research-history",
                        "evidence": [evidence("W", w, "beta", "store", "sigma"), evidence("R", r, "store", "to_llm")],
                        "setup": "Use the reviewed ShortTermMemory binding; start one conversation and an independent instance.",
                        "check": "Inspect SDK history before and after the configured window fills, and in the fresh instance.",
                        "oracles": ["O_W", "O_R"],
                    })
        if r["beta"] == "file" and {"named-builder-return", "named-builder-field-write"} <= kinds:
            source = FILE_SOURCES.get((r["l"].rpartition(":")[0], r["fn"])) if profile == "hermes" else None
            cases.append({
                "mechanism": "file-to-prompt-field",
                "evidence": [evidence("R", r, "beta", "store", "iota_k", "to_llm", "prompt_evidence")],
                "source": source, "adapter": "hermes-session" if source else None,
                "setup": f"Seed {source or 'source file'} in an isolated home and exercise a matched control.",
                "check": "Observe the exact read and the message role containing the marker at the SDK.",
                "oracles": ["O_W", "O_R"] if source == "memory" else ["O_R"],
            })
        if not (r["beta"] == "vector" and r["rho_k"] == "semantic" and r["to_llm"] == "1"
                and r["store"].startswith("coll:") and r["store"][5:]):
            continue
        for w in tables["W"]:
            if (w["beta"], w["store"]) != (r["beta"], r["store"]):
                continue
            bound = (profile == "researchagent" and w["fn"] == "add_documents" and r["fn"] == "search"
                     and all(row["l"].rpartition(":")[0] == "agent/embedding.py" for row in (w, r)))
            cases.append({
                "mechanism": "vector-write-recall", "collection": r["store"][5:],
                "evidence": [evidence("W", w, "beta", "store", "k_i"), evidence("R", r, "store", "rho_k", "to_llm")],
                "adapter": "research-vector" if bound else None,
                "setup": "Create the discovered collection in disposable storage; compare empty and seeded sessions.",
                "check": "Observe the stored record, recall result and serialized request in a fresh agent.",
                "oracles": ["O_W", "O_R"],
            })
            store_id = r["beta"] + ":" + r["store"]
            if bound and store_id in tables.get("A", {}).get("observed_delete_matches", []):
                cases.append({
                    "mechanism": "collection-reset", "collection": r["store"][5:], "adapter": "research-reset",
                    "evidence": [*cases[-1]["evidence"], {"table": "A", "observed_delete_matches": store_id}],
                    "setup": "Seed a temporary user collection; read it before clearing it through the memory API.",
                    "check": "Open a fresh instance and compare the collection and SDK request after reset.",
                    "oracles": ["O_W", "O_R"],
                })
    for k in tables["K"]:
        trigger = k["theta_j"]
        if trigger == "manual" or trigger.startswith("trigger:"):
            site = (k["l"].rpartition(":")[0], k["fn"])
            route = profile == "hermes" and site in ROUTES
            summary = profile == "hermes" and (site in {
                ("gateway/session_mutation_compress.py", "summarize"),
                ("agent/conversation_compression_manual.py", "compress_now"),
            } or route and site[0] in {"agent/turn_preflight.py", "agent/turn_context_compaction.py",
                                       "agent/turn_overflow.py", "agent/turn_recovery.py", "gateway/run_turn_hygiene.py"})
            cases.append({
                "mechanism": "compression-event", "adapter": "hermes-summary" if summary else "hermes-route" if route else None,
                "evidence": [evidence("K", k, "callee", "theta_j", "mu_j")],
                "setup": f"Exercise {trigger} with a labeled history and a control history.",
                "check": f"Observe entry at {k['l']} before comparing the compression output.",
                "oracles": ["O_W", "O_K", "O_R"] if summary and site[0] == "gateway/session_mutation_compress.py" else ["O_K"],
            })
    return cases


def openclaw_index_cases(rows):
    directory = "extensions/memory-core/src/memory/"
    def matching(module, fn, verb, clause, key):
        return [evidence("PreparedTableSites", r, "verb", "clause", "table_key") for r in rows
                if r["l"].rpartition(":")[0] == directory + module and
                (r["fn"], r["verb"], r["clause"], r["table_key"]) == (fn, verb, clause, key)]

    chunk_read = matching("manager-search.ts", "searchChunksByEmbedding", "select", "from", "literal:memory_index_chunks")
    prov_read = matching("manager-search.ts", "readChunkProvenance", "select", "from",
                         "literal:memory_index_chunk_provenance")
    if len(chunk_read) != 1:
        return []
    result = []
    for mode, key in (("chunk", "literal:memory_index_chunks"),
                      ("metadata", "variable:MEMORY_INDEX_CHUNK_RECALL_METADATA_TABLE"),
                      ("provenance", "variable:MEMORY_INDEX_CHUNK_PROVENANCE_TABLE")):
        writes = matching("manager-embedding-ops.ts", "writeChunks", "insert", "into", key)
        if len(writes) != 1 or (mode == "provenance" and len(prov_read) != 1):
            continue
        result.append({"mechanism": "sqlite-chunk-index", "mode": mode, "adapter": "openclaw-index",
                       "evidence": writes + chunk_read + (prov_read if mode == "provenance" else []),
                       "setup": "Publish two chunks with distinct fixed vectors and reindex one path in a temporary SQLite database.",
                       "check": "Reopen read-only, inspect the selected table by chunk ID and compare the top result of two vector queries.",
                       "oracles": ["O_W"]})
    return result


def research_revision(checkout):
    manifest = json.loads((RESULTS / "researchagent_v2/source-hashes.json").read_text(encoding="utf-8-sig"))
    for item in manifest:
        parts = PureWindowsPath(item["Path"]).parts
        relative = Path(*parts[parts.index("source") + 1:])
        if digest(checkout / relative) != item["Hash"].lower():
            raise ValueError(f"Source differs from the analyzed snapshot: {relative}")


def run(plan, checkout, snapshot, local_recall=False, jobs=1, evidence_dir=None):
    if plan.get("input_layout") == "evidence-dir" and evidence_dir is None:
        raise ValueError("Supply --evidence-dir to validate this plan against its W/K/R files.")
    if plan != generate(plan["agent"], evidence_dir):
        raise ValueError("Plan differs from current evidence or generator. Generate it again.")
    def evaluate(case):
        oracles = {key: "not-measured" if key in case["oracles"] or key == "O_A" else "not-applicable"
                   for key in ("O_W", "O_K", "O_R", "O_A")}
        if case["mechanism"] == "file-to-prompt-field":
            oracles["O_W"] = "not-measured"
        record = {"id": case["id"], "status": "needs-adapter", "oracles": oracles, "observations": []}
        if case["adapter"] is None:
            return record
        try:
            if case["adapter"] == "hermes-session":
                if snapshot is None:
                    raise ValueError("Hermes requires --snapshot for source verification.")
                commands = [(HERMES_TESTS / "check_sdk_turn.py", snapshot, checkout, case["source"], case["evidence"][0]["l"])]
                if case["source"] == "memory":
                    commands.append((HERMES_TESTS / "check_session_payload.py", snapshot, checkout))
                    if local_recall:
                        commands.append((*commands[0], "--local-recall"))
            elif case["adapter"] == "hermes-store":
                if snapshot is None:
                    raise ValueError("Hermes requires --snapshot for source verification.")
                commands = [(Path(__file__).with_name("hermes_store.py"), checkout, snapshot,
                             case["evidence"][0]["l"], case["mode"])]
            elif case["adapter"] == "hermes-summary":
                if snapshot is None:
                    raise ValueError("Hermes requires --snapshot for source verification.")
                row = case["evidence"][0]
                commands = [(Path(__file__).with_name("hermes_compression.py"), checkout, snapshot, row["l"], row["theta_j"])]
            elif case["adapter"] == "hermes-route":
                if snapshot is None:
                    raise ValueError("Hermes requires --snapshot for source verification.")
                row = case["evidence"][0]
                commands = [(Path(__file__).with_name("hermes_routes.py"), checkout, snapshot, row["l"], row["fn"])]
            elif case["adapter"] == "openclaw-index":
                commands = [(Path(__file__).with_name("openclaw_index.mjs"), checkout, case["mode"],
                             *(row["l"] for row in case["evidence"]))]
            elif case["adapter"] in {"openclaw-dreaming", "openclaw-tool"}:
                script = "openclaw_tool.mjs" if case["adapter"] == "openclaw-tool" else "openclaw_dreaming.mjs"
                commands = [(Path(__file__).with_name(script), checkout, case["evidence"][0]["l"], case["mode"])]
            else:
                research_revision(checkout)
                args = [case["adapter"].removeprefix("research-")]
                if "collection" in case:
                    args.append(case["collection"])
                commands = [(Path(__file__).with_name("research_memory.py"), checkout, *args)]
            for command in commands:
                env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONOPTIMIZE": "0"}
                runtime = ["node", "--experimental-vm-modules"] if command[0].suffix == ".mjs" else [sys.executable, "-B"]
                result = subprocess.run([*runtime, *command], env=env, cwd=ROOT,
                                        capture_output=True, encoding="utf-8", errors="replace", timeout=300)
                for line in result.stdout.splitlines():
                    if line.startswith("PASS"):
                        record["observations"].append(line)
                    if line.startswith("RECALL "):
                        record["local_factual_recall"] = json.loads(line.removeprefix("RECALL "))
                    if line.startswith("ORACLE "):
                        _, key, status = line.split()
                        if key in case["oracles"] and status in {"observed", "not-observed"}:
                            oracles[key] = status
                if result.returncode:
                    print(result.stdout[-2500:], file=sys.stderr)
                    print(result.stderr, file=sys.stderr)
                    raise RuntimeError(f"{command[0].name} exited {result.returncode}; see stderr")
                if command[0].name == "check_sdk_turn.py":
                    oracles["O_R"] = "observed"
            if case["adapter"] == "hermes-route" and any(msg.startswith("PASS route ") for msg in record["observations"]):
                record["status"] = "route-verified"
                return record
            if any(oracles[key] != "observed" for key in case["oracles"]):
                raise RuntimeError("Adapter finished without all expected observations.")
            record["status"] = "passed"
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            status = "failed" if "not-observed" in oracles.values() else "incomplete"
            record.update(status=status, reason=str(exc))
        return record

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        records = []
        for case, record in zip(plan["cases"], pool.map(evaluate, plan["cases"])):
            print(f"{len(records) + 1}/{len(plan['cases'])} {case['evidence'][0]['l']} {record['status']}", flush=True)
            records.append(record)
    return {"agent": plan["agent"], "inputs": plan["inputs"], "results": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("generate")
    create.add_argument("agent", help="Agent label used for case IDs.")
    execute = commands.add_parser("run")
    execute.add_argument("plan", type=Path)
    execute.add_argument("--checkout", type=Path)
    execute.add_argument("--snapshot", type=Path)
    execute.add_argument("--local-recall", action="store_true", help="Also test ordinary recall using Qwen on localhost.")
    execute.add_argument("--jobs", type=int, choices=(1, 2, 3), default=1, help="Maximum concurrent isolated test processes.")
    for command in (create, execute):
        command.add_argument("--evidence-dir", type=Path, help="Directory containing W.csv, K.csv, R.csv and optional A.json. Use agent-independent selection.")
        command.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.evidence_dir and any(args.out.resolve() == (args.evidence_dir / name).resolve()
                                 for name in ("W.csv", "K.csv", "R.csv", "A.json")):
        parser.error("Choose an output file separate from the input evidence.")
    if args.action == "generate":
        if args.agent not in INPUTS and args.evidence_dir is None:
            parser.error("Supply --evidence-dir for an agent without a built-in profile.")
        try:
            data = generate(args.agent, args.evidence_dir)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
    else:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        if args.out.resolve() == args.plan.resolve():
            parser.error("Choose different files for the plan and result.")
        if args.evidence_dir is None and plan.get("input_layout") != "evidence-dir" and not args.checkout:
            parser.error("--checkout is required to execute a built-in plan.")
        try:
            data = run(plan, args.checkout.resolve() if args.checkout else None,
                       args.snapshot.resolve() if args.snapshot else None, args.local_recall, args.jobs, args.evidence_dir)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return int(any(row["status"] in {"failed", "incomplete"} for row in data.get("results", [])))


if __name__ == "__main__":
    sys.exit(main())
