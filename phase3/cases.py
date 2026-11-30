"""Generate and execute offline memory mechanism checks from Phase II evidence."""
import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path, PureWindowsPath

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
INPUTS = {
    "hermes": ("hermes_v4", "session-prompt/field-hermes"),
    "researchagent": ("researchagent_v2", "session-prompt/field-researchagent"),
}
HERMES_TESTS = RESULTS / "session-prompt"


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
    return {"agent": agent, "inputs": {key: {"file": path.relative_to(ROOT).as_posix(), "sha256": digest(path)}
                                       for key, path in paths.items()}, "cases": derive_cases(agent, tables)}


def derive_cases(agent, tables):
    cases = []
    for r in tables["R"]:
        kinds = {value.partition("@")[0] for value in r["prompt_evidence"].split("|")}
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
            bound = (agent == "hermes" and r["l"].rpartition(":")[0] == "tools/memory_tool_store.py"
                     and r["fn"] == "_read_raw_checked" and "session-start" in r["iota_k"].split("+"))
            cases.append({
                "mechanism": "file-to-prompt-field",
                "evidence": [evidence("R", r, "beta", "store", "iota_k", "to_llm", "prompt_evidence")],
                "adapter": "hermes-session" if bound else None,
                "setup": ("Seed MEMORY.md in a temporary home (adapter-supplied physical store)."
                          if bound else "Identify the physical store and an isolated setup for this read."),
                "check": ("Compare cached and refreshed content; compare enabled and disabled SDK requests."
                          if bound else "Observe whether this read reaches the prompt in a configured session."),
                "oracles": ["O_R"],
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
    for k in tables["K"]:
        trigger = k["theta_j"]
        if trigger == "manual" or trigger.startswith("trigger:"):
            cases.append({
                "mechanism": "compression-event", "adapter": None,
                "evidence": [evidence("K", k, "callee", "theta_j", "mu_j")],
                "setup": f"Exercise {trigger} with a labeled history and a control history.",
                "check": f"Observe entry at {k['l']} before comparing the compression output.",
                "oracles": ["O_K"],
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


def run(plan, checkout, snapshot):
    if plan != generate(plan["agent"]):
        raise ValueError("Plan differs from current evidence or generator. Generate it again.")
    records = []
    for case in plan["cases"]:
        oracles = {key: "not-measured" if key in case["oracles"] or key == "O_A" else "not-applicable"
                   for key in ("O_W", "O_K", "O_R", "O_A")}
        if case["mechanism"] == "file-to-prompt-field":
            oracles["O_W"] = "not-measured"
        record = {"id": case["id"], "status": "needs-adapter", "oracles": oracles, "observations": []}
        records.append(record)
        if case["adapter"] is None:
            continue
        try:
            if case["adapter"] == "hermes-session":
                if snapshot is None:
                    raise ValueError("Hermes requires --snapshot for source verification.")
                commands = [(HERMES_TESTS / name, snapshot, checkout) for name in
                            ("check_sdk_turn.py", "check_session_payload.py")]
            else:
                research_revision(checkout)
                args = ["vector", case["collection"]] if case["adapter"] == "research-vector" else ["history"]
                commands = [(Path(__file__).with_name("research_memory.py"), checkout, *args)]
            for command in commands:
                env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONOPTIMIZE": "0"}
                result = subprocess.run([sys.executable, "-B", *command], env=env, cwd=ROOT,
                                        capture_output=True, encoding="utf-8", errors="replace", timeout=300)
                for line in result.stdout.splitlines():
                    if line.startswith("PASS"):
                        record["observations"].append(line)
                    if line.startswith("ORACLE "):
                        _, key, status = line.split()
                        if key in case["oracles"] and status in {"observed", "not-observed"}:
                            oracles[key] = status
                if result.returncode:
                    print(result.stderr, file=sys.stderr)
                    raise RuntimeError(f"{command[0].name} exited {result.returncode}; see stderr")
                if command[0].name == "check_sdk_turn.py":
                    oracles["O_R"] = "observed"
            if any(oracles[key] != "observed" for key in case["oracles"]):
                raise RuntimeError("Adapter finished without all expected observations.")
            record["status"] = "passed"
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            status = "failed" if "not-observed" in oracles.values() else "incomplete"
            record.update(status=status, reason=str(exc))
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
    for command in (create, execute):
        command.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.action == "generate":
        data = generate(args.agent)
    else:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        if args.out.resolve() == args.plan.resolve():
            parser.error("Choose different files for the plan and result.")
        data = run(plan, args.checkout.resolve(), args.snapshot.resolve() if args.snapshot else None)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return int(any(row["status"] in {"failed", "incomplete"} for row in data.get("results", [])))


if __name__ == "__main__":
    sys.exit(main())
