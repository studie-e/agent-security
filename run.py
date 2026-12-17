"""Run a CodeQL memory analysis on a fresh source tree or an existing database."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from aggregate import aggregate

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / "codeql" / ("codeql.exe" if os.name == "nt" else "codeql")
DEFAULT = ["W", "K", "R", "Omega", "StoreFlow", "Structure", "WritePaths", "ReadPaths"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", choices=["python", "javascript"], required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--source", type=Path)
    source.add_argument("--database", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--codeql", default=os.getenv("CODEQL") or (str(LOCAL) if LOCAL.is_file() else "codeql"))
    parser.add_argument("--ram", type=int, default=6000)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--queries", nargs="+", help="Query names without .ql")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    pack = ROOT / ("core" if args.language == "python" else "core-js")
    queries = args.queries or DEFAULT + (["SnapshotReads"] if args.language == "python" else [])
    if not set(queries) <= {p.stem for p in pack.glob("*.ql")}:
        parser.error("Unknown query for this language")
    target = (args.source or args.database).resolve()
    if not target.is_dir() or out.is_relative_to(target):
        parser.error("Input must be a directory and output must be outside it")
    db = out / "db" if args.source else target
    state_file = out / "run-status.json"
    config = dict(language=args.language, database=str(db), input=str(target), queries=queries,
                  pack={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in pack.iterdir() if p.suffix in {".ql", ".qll", ".yml"}})
    if args.resume:
        state = json.loads(state_file.read_text(encoding="utf-8"))
        if state["config"] != config or not (db / "codeql-database.yml").is_file():
            parser.error("Resume requires the same input, built database, queries and pack")
    else:
        out.mkdir(parents=True, exist_ok=True)
        if any(out.iterdir()):
            parser.error("Choose an empty output directory or use --resume")
        state = {"config": config, "seconds": {}}

    def save(step):
        state["step"] = step
        tmp = state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
        tmp.replace(state_file)

    def invoke(*cmd):
        subprocess.run([args.codeql, *cmd], check=True)

    options = [f"--ram={args.ram}", f"--threads={args.threads}", f"--common-caches={out / 'cache'}"]
    os.environ["PATH"] = str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"]
    if args.source and not args.resume:
        save("database")
        language = "javascript-typescript" if args.language == "javascript" else "python"
        invoke("database", "create", db, f"--language={language}", f"--source-root={target}", *options)
    for name in queries:
        csv = out / f"{name}.csv"
        if name in state["seconds"] and csv.is_file():
            continue
        save(name)
        print(f"Running {name}", flush=True)
        start = time.monotonic()
        bqrs = out / f"{name}.bqrs"
        invoke("query", "run", pack / f"{name}.ql", "-d", db, "-o", bqrs, *options)
        invoke("bqrs", "decode", bqrs, "--format=csv", f"--output={csv}")
        state["seconds"][name] = round(time.monotonic() - start, 2)
    save("aggregate")
    aggregate(out, args.language)
    save("complete")


if __name__ == "__main__":
    main()
