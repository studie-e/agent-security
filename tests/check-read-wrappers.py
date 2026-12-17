"""Check read values that are consumed, returned, discarded or left unused."""
import csv
import sys
from pathlib import Path

directory = Path(sys.argv[1])
with (directory / "R.csv").open(encoding="utf-8-sig", newline="") as stream:
    reads = list(csv.DictReader(stream))

observed = [
    (row["fn"], row["store"], row["to_llm"])
    for row in reads if row["l"].startswith("read_wrappers.py:")
]
expected = [
    ("consume_inside", "param:path", "1"),
    ("discard", "param:path", "0"),
    ("run", "lit:forwarded.txt", "1"),
    ("run", "lit:unused.txt", "0"),
]
assert sorted(observed) == sorted(expected), observed
for store in ("lit:forward.txt", "lit:dispatch.txt"):
    assert any(r["store"] == store and r["to_llm"] == "1" for r in reads), store
batch_slots = sorted(
    (row["store"], row["to_llm"]) for row in reads if row["l"].startswith("tuple_arguments.py:")
)
assert batch_slots == [("lit:body.txt", "1"), ("lit:label.txt", "0")], batch_slots
print("PASS: read wrappers, existing dispatch cases and positional arguments in unpacked tuples")
