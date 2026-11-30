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


def load_table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def evidence(table, row, *columns):
    return {"table": table, **{key: row[key] for key in ("l", "fn", *columns)}}


def generate(agent):
    full, latest = INPUTS[agent]
    paths = {"W": RESULTS / full / "W.csv", "K": RESULTS / full / "K.csv",
             "R": RESULTS / latest / "R.csv"}
    tables = {key: load_table(path) for key, path in paths.items()}
    paths["A"] = RESULTS / full / "A.json"
    architecture = json.loads(paths["A"].read_text(encoding="utf-8-sig"))
    tables["A"] = architecture
    return {"agent": agent, "inputs": {key: {"file": path.relative_to(ROOT).as_posix(), "sha256": digest(path)}
                                       for key, path in paths.items()},
            "architecture": {key: architecture.get(key) for key in
                             ("status", "Gamma", "Omega", "Delta", "Lambda_prime", "observed_delete_matches")},
            "cases": derive_cases(agent, tables)}


def derive_cases(agent, tables):
    cases = []
    if agent == "openclaw":
        modes = {"91": "inline", "108": "separate", "145": "deep"}
        for w in tables["W"]:
            filename, _, line = w["l"].rpartition(":")
            if (filename == "extensions/memory-core/src/dreaming-markdown.ts" and w["beta"] == "file"
                    and line in modes and w["fn"] == ("writeDeepDreamingReport" if line == "145" else "writeDailyDreamingPhaseBlock")):
                cases.append({"mechanism": "dreaming-report", "adapter": "openclaw-dreaming", "mode": modes[line],
                              "evidence": [evidence("W", w, "beta", "store", "sigma")],
                              "setup": "Create a daily note in a disposable workspace and vary the storage mode.",
                              "check": "Verify the selected write site, replacement and preservation of the operator note.",
                              "oracles": ["O_W"]})
    for r in tables["R"]:
        kinds = {value.partition("@")[0] for value in r.get("prompt_evidence", "").split("|")}
        # This unresolved key points to a declaration. The reviewed adapter checks
        # whether the exact live ShortTermMemory instance supplies the request.
        if (agent == "researchagent" and r["beta"] == "ram" and r["fn"] == "get"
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
            source = FILE_SOURCES.get((r["l"].rpartition(":")[0], r["fn"])) if agent == "hermes" else None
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
            bound = (agent == "researchagent" and w["fn"] == "add_documents" and r["fn"] == "search"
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
            route = agent == "hermes" and site in ROUTES
            summary = agent == "hermes" and (site in {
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
    for case in cases:
        identity = json.dumps(case["evidence"], sort_keys=True).encode()
        case["id"] = agent + "-" + hashlib.sha256(identity).hexdigest()[:16]
    cases.sort(key=lambda case: case["id"])
    return cases


def research_revision(checkout):
    manifest = json.loads((RESULTS / "researchagent_v2/source-hashes.json").read_text(encoding="utf-8-sig"))
    for item in manifest:
        parts = PureWindowsPath(item["Path"]).parts
        relative = Path(*parts[parts.index("source") + 1:])
        if digest(checkout / relative) != item["Hash"].lower():
            raise ValueError(f"Source differs from the analyzed snapshot: {relative}")


def run(plan, checkout, snapshot, local_recall=False, jobs=1):
    if plan != generate(plan["agent"]):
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
            elif case["adapter"] == "openclaw-dreaming":
                commands = [(Path(__file__).with_name("openclaw_dreaming.mjs"), checkout, case["evidence"][0]["l"], case["mode"])]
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
    create.add_argument("agent", choices=INPUTS)
    execute = commands.add_parser("run")
    execute.add_argument("plan", type=Path)
    execute.add_argument("--checkout", required=True, type=Path)
    execute.add_argument("--snapshot", type=Path)
    execute.add_argument("--local-recall", action="store_true", help="Also test ordinary recall using Qwen on localhost.")
    execute.add_argument("--jobs", type=int, choices=(1, 2, 3), default=1, help="Maximum concurrent isolated test processes.")
    for command in (create, execute):
        command.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.action == "generate":
        data = generate(args.agent)
    else:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        if args.out.resolve() == args.plan.resolve():
            parser.error("Choose different files for the plan and result.")
        data = run(plan, args.checkout.resolve(), args.snapshot.resolve() if args.snapshot else None, args.local_recall, args.jobs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return int(any(row["status"] in {"failed", "incomplete"} for row in data.get("results", [])))


if __name__ == "__main__":
    sys.exit(main())
