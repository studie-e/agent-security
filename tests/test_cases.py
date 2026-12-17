import csv
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from cases import COLUMNS, derive_cases, generate, run
from aggregate import aggregate


class Cases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.w = dict(l="one.py:3", fn="put", beta="vector", store="coll:notes", k_i="manual")
        self.r = dict(l="two.py:6", fn="lookup", beta="vector", store="coll:notes",
                      rho_k="semantic", to_llm="1", iota_k="on-demand")
        self.k = dict(l="two.py:7", fn="step", callee="compact", theta_j="manual", mu_j="summary")
        self.tables = {"W": [self.w], "R": [self.r], "K": [self.k]}
        self.write_input()

    def write_input(self):
        for name, rows in self.tables.items():
            with (self.base / f"{name}.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else COLUMNS[name])
                writer.writeheader()
                writer.writerows(rows)

    def test_label_does_not_control_selection(self):
        first = generate("red", self.base)
        second = generate("blue", self.base)
        self.assertEqual(first["cases"], second["cases"])
        self.assertEqual({c["mechanism"] for c in first["cases"]},
                         {"vector-write-recall", "compression-event"})
        self.w.update(fn="other", l="replaced.ts:26")
        self.r.update(fn="unrelated", l="elsewhere.ts:20")
        self.assertEqual(len(derive_cases(self.tables)), 2)
        self.r["store"] = "coll:other"
        self.assertEqual([c["mechanism"] for c in derive_cases(self.tables)], ["compression-event"])

    def test_no_false_join(self):
        self.k["theta_j"] = "unknown"
        for backend, key in [("file", "?"), ("vector", "coll:"), ("file", "param:path"),
                             ("ram", "unresolved:instance:x"), ("sql", "db:unresolved:x:table:t")]:
            self.w.update(beta=backend, store=key)
            self.r.update(beta=backend, store=key)
            self.assertEqual(derive_cases(self.tables), [])
        self.r.update(beta="file", store="lit:note", to_llm="0")
        self.w.update(beta="file", store="lit:note")
        self.assertEqual(derive_cases(self.tables), [])
        self.r["prompt_evidence"] = "named-builder-return@a|named-builder-field-write@b"
        self.assertEqual(derive_cases(self.tables)[0]["oracles"], ["O_R"])

    def test_static_keys_and_duplicates(self):
        self.tables["W"].append(self.w)
        self.k["theta_j"] = "trigger:budget"
        for backend, key in [("file", "lit:note"), ("sql", "table:t"), ("sql", "db:lit:x:table:t")]:
            self.w.update(beta=backend, store=key)
            self.r.update(beta=backend, store=key, rho_k="scan")
            self.assertCountEqual([c["mechanism"] for c in derive_cases(self.tables)],
                                  ["write-recall", "compression-event"])

    def test_reject_changed_evidence_and_plan(self):
        plan = generate("demo", self.base)
        self.r["to_llm"] = "0"
        self.write_input()
        with self.assertRaises(ValueError):
            run(plan, self.base)
        plan = generate("demo", self.base)
        plan["cases"].clear()
        with self.assertRaises(ValueError):
            run(plan, self.base)

    def test_execution_contract(self):
        plan = generate("demo", self.base)
        self.assertTrue(all(x["status"] == "needs-adapter" for x in run(plan, self.base)["results"]))
        adapter = self.base / "probe.py"
        adapter.write_text(
            'import json, sys\n'
            'case = json.load(sys.stdin)\n'
            'print(json.dumps({"oracles": {k: True for k in case["oracles"]}}))\n',
            encoding="utf-8")
        self.assertEqual([x["status"] for x in run(plan, self.base, adapter)["results"]], ["passed"] * 2)
        for result, expected in [({"O_W": True}, "incomplete"), ({"O_W": False}, "failed"),
                                 ({"O_W": 1, "O_R": "true"}, "incomplete")]:
            adapter.write_text(f'print({json.dumps({"oracles": result})!r})', encoding="utf-8")
            records = run(plan, self.base, adapter)["results"]
            self.assertCountEqual([r["status"] for r in records], [expected, "incomplete"])

    def test_bad_csv(self):
        (self.base / "W.csv").write_text("l,fn\na,b\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "missing columns"):
            generate("demo", self.base)

    def test_incomplete_aggregate(self):
        self.w.update(store="?", sigma="append")
        self.r.update(store="?")
        self.tables["W"].append(self.w)
        self.write_input()
        (self.base / "K.csv").unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            data = aggregate(self.base, "python")
        self.assertEqual(data["status"], "incomplete")
        self.assertEqual(data["missing_queries"], ["K", "Omega", "StoreFlow"])
        self.assertEqual(data["memory_stores"], [])
        self.assertEqual((data["n_writes"], data["n_unique_write_sites"]), (2, 1))
        self.assertTrue(all(data[k] is None for k in ("Delta", "Gamma", "Omega", "Lambda", "Lambda_prime")))
