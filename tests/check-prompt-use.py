"""Verify positive and negative prompt-use evidence in the Python fixture results."""
import csv
import sys
from pathlib import Path

with (Path(sys.argv[1]) / "R.csv").open(encoding="utf-8-sig", newline="") as stream:
    observed = {
        row["store"]: (row["to_llm"], {e.partition("@")[0] for e in row["prompt_evidence"].split("|") if e})
        for row in csv.DictReader(stream)
        if row["l"].partition(":")[0] in {"prompt_use.py", "receiver_content.py", "receiver_use.py"}
    }

expected = {
    "lit:discarded-policy.txt": ("0", set()),
    "lit:builder-policy.txt": ("0", {"named-builder-return"}),
    "lit:system-slot.txt": ("1", {"system-message-content", "sdk-system-message"}),
    "lit:user-slot.txt": ("1", set()),
    "lit:ambiguous-role.txt": ("1", set()),
    "lit:instructions.txt": ("1", {"sdk-system-argument"}),
    "lit:forwarded-note.txt": ("0", {"named-builder-return", "named-builder-field-write", "system-message-content"}),
    "lit:unused-note.txt": ("0", set()),
    "lit:other-instance.txt": ("0", set()),
}
assert observed == expected, observed
print("PASS: 9 prompt cases, including forwarded returns and separate receivers")
