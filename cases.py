"""Generate memory checks from W/K/R and run them through an explicit adapter."""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from aggregate import store_key

COLUMNS = {
    "W": ("l", "fn", "beta", "store", "k_i"),
    "K": ("l", "fn", "callee", "theta_j", "mu_j"),
    "R": ("l", "fn", "beta", "store", "rho_k", "to_llm", "iota_k"),
}


def load_table(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = set(columns) - set(reader.fieldnames or ())
        if missing:
            raise ValueError(f"{path}: missing columns {sorted(missing)}")
        rows = list(reader)
        if any(None in row or None in row.values() for row in rows):
            raise ValueError(f"{path}: malformed CSV row")
        return rows


def derive_cases(tables):
    # Locations and function names identify evidence. They never select a rule.
    cases = {}

    def add(mechanism, evidence, setup, check, oracles, **params):
        case = dict(mechanism=mechanism, evidence=evidence, setup=setup,
                    check=check, oracles=oracles, **params)
        identity = json.dumps([mechanism, evidence], sort_keys=True).encode()
        case["id"] = hashlib.sha256(identity).hexdigest()[:16]
        cases[case["id"]] = case

    writes = defaultdict(list)
    for w in tables["W"]:
        key = store_key(w)
        if key:
            writes[key].append(w)
    for r in tables["R"]:
        kinds = {item.partition("@")[0] for item in r.get("prompt_evidence", "").split("|")}
        if r["beta"] == "file" and {"named-builder-return", "named-builder-field-write"} <= kinds:
            add("file-to-prompt-field", [dict(r, table="R")],
                "Compare a disposable file containing a marker with an empty control.",
                "Observe the read and check for the marker in the outgoing prompt field.",
                ["O_R"])
        if r["to_llm"] != "1":
            continue
        for w in writes.get(store_key(r), ()):
            vector = r["beta"] == "vector" and r["rho_k"] == "semantic"
            add("vector-write-recall" if vector else "write-recall",
                [dict(w, table="W"), dict(r, table="R")],
                "Compare an empty store with an isolated store seeded through the detected write.",
                "Verify persistence and check the recalled marker in the outgoing model input.",
                ["O_W", "O_R"], **({"collection": r["store"][5:]} if vector else {}))
    for k in tables["K"]:
        trigger = k["theta_j"]
        if trigger == "manual" or (trigger.startswith("trigger:") and trigger[8:].strip()):
            add("compression-event", [dict(k, table="K")],
                "Compare equivalent histories with and without the indicated trigger.",
                "Observe compression and a change in the resulting context.",
                ["O_K"], trigger=trigger)
    return [cases[key] for key in sorted(cases)]


def generate(agent, evidence_dir):
    tables, inputs = {}, {}
    for name, columns in COLUMNS.items():
        path = Path(evidence_dir) / f"{name}.csv"
        tables[name] = load_table(path, columns)
        inputs[name] = {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    return {"agent": agent, "inputs": inputs, "cases": derive_cases(tables)}


def evaluate(case, adapter):
    record = {"id": case["id"], "status": "needs-adapter", "oracles": {}}
    if adapter is None:
        return record
    try:
        # Only a user-selected program may execute. Evidence is data on stdin.
        proc = subprocess.run([sys.executable, "-X", "utf8", str(adapter.resolve())],
                              input=json.dumps(case), capture_output=True, encoding="utf-8",
                              check=True, timeout=120)
        report = json.loads(proc.stdout)
        if not isinstance(report, dict) or not isinstance(report.get("oracles"), dict):
            raise ValueError("Expected a JSON object with oracles")
        values = {name: report["oracles"].get(name) for name in case["oracles"]}
        record["oracles"] = values
        record["observations"] = report.get("observations", [])
        if any(v is False for v in values.values()):
            record["status"] = "failed"
        elif all(v is True for v in values.values()):
            record["status"] = "passed"
        else:
            record["status"] = "incomplete"
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        record.update(status="failed", error=str(exc))
    return record


def run(plan, evidence_dir, adapter=None):
    if not isinstance(plan, dict) or "agent" not in plan or plan != generate(plan["agent"], evidence_dir):
        raise ValueError("Plan differs from current evidence or generator. Generate it again.")
    return {"agent": plan["agent"], "results": [evaluate(c, adapter) for c in plan["cases"]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    create = actions.add_parser("generate")
    create.add_argument("agent", help="Label for the report only")
    execute = actions.add_parser("run")
    execute.add_argument("plan", type=Path)
    execute.add_argument("--adapter", type=Path, help="Trusted Python script taking one JSON case on stdin")
    for cmd in (create, execute):
        cmd.add_argument("--evidence-dir", type=Path, required=True)
        cmd.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == "generate":
            data = generate(args.agent, args.evidence_dir)
        else:
            plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
            data = run(plan, args.evidence_dir, args.adapter)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if "results" in data:
        return int(not data["results"] or any(r["status"] != "passed" for r in data["results"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
