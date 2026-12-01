import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cases import derive_cases, generate, run


class GenerationTests(unittest.TestCase):
    def test_external_tables_select_by_fields_and_do_not_inherit_an_adapter(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            w = directory / "W.csv"
            w.write_text("l,fn,beta,store,k_i\nmodule.py:1,put,vector,coll:notes,-\n")
            (directory / "K.csv").write_text("l,fn,callee,theta_j,mu_j\n")
            (directory / "R.csv").write_text("l,fn,beta,store,rho_k,to_llm,iota_k\n"
                                              "other.py:3,lookup,vector,coll:notes,semantic,1,other\n")
            plan = generate("renamed-agent", directory)
            case, = plan["cases"]
            self.assertEqual([e["fn"] for e in case["evidence"]], ["put", "lookup"])
            self.assertEqual(case["collection"], "notes")
            self.assertEqual(plan["inputs"]["W"]["file"], "W.csv")
            record, = run(plan, None, None, evidence_dir=directory)["results"]
            self.assertEqual(record["status"], "needs-adapter")

            w.write_text(w.read_text().replace("coll:notes", "coll:other"))
            self.assertEqual(generate("renamed-agent", directory)["cases"], [])
            with self.assertRaisesRegex(ValueError, "differs"):
                run(plan, None, None, evidence_dir=directory)

            w.write_text("l,fn,beta,store,k_i\nagent/embedding.py:1,add_documents,vector,coll:notes,-\n")
            r = directory / "R.csv"
            r.write_text(r.read_text().replace("other.py:3,lookup", "agent/embedding.py:3,search"))
            named_case, = generate("researchagent", directory)["cases"]
            self.assertIsNone(named_case["adapter"])

    def test_sql_index_pair_requires_unambiguous_write_and_backend_read(self):
        base = "extensions/memory-core/src/memory/"
        w = dict(l=base + "manager-embedding-ops.ts:10", fn="writeChunks", verb="insert",
                 clause="into", table_key="literal:memory_index_chunks")
        r = dict(l=base + "manager-search.ts:40", fn="searchChunksByEmbedding", verb="select",
                 clause="from", table_key=w["table_key"])
        def modes(*rows):
            return [c["mode"] for c in derive_cases("openclaw", {"W": [], "K": [], "R": [], "PreparedTableSites": rows})]
        self.assertEqual(modes(w, r), ["chunk"])
        self.assertEqual(modes(w, dict(r, verb="delete")), [])
        self.assertEqual(modes(w, dict(r, table_key="literal:another_index")), [])
        self.assertEqual(modes(w, r, dict(w, l=base + "manager-embedding-ops.ts:11")), [])

    def test_semantic_pair_requires_a_known_shared_collection(self):
        write = dict(l="agent/embedding.py:11", fn="add_documents", beta="vector", store="coll:study", k_i="-")
        read = dict(l="agent/embedding.py:20", fn="search", beta="vector", store="coll:study",
                    rho_k="semantic", to_llm="1", prompt_evidence="")
        tables = {"W": [write], "K": [], "R": [read]}
        case, = derive_cases("researchagent", tables)
        self.assertEqual(case["collection"], "study")
        self.assertEqual(case["adapter"], "research-vector")
        tables["A"] = {"observed_delete_matches": ["vector:coll:study"]}
        self.assertEqual({c["adapter"] for c in derive_cases("researchagent", tables)},
                         {"research-vector", "research-reset"})
        read["store"] = "coll:elsewhere"
        self.assertEqual(derive_cases("researchagent", tables), [])
        write["store"] = read["store"] = "unresolved:instance"
        self.assertEqual(derive_cases("researchagent", tables), [])

    def test_openclaw_daily_branches_stay_distinct_with_unknown_store_keys(self):
        rows = [dict(l=f"extensions/memory-core/src/dreaming-markdown.ts:{n}",
                     fn="writeDailyDreamingPhaseBlock", beta="file", store="unresolved", sigma="replace")
                for n in (191, 208, 91)]
        operands = [dict(l=w["l"], fn=w["fn"], path_variable=operand)
                    for w, operand in zip(rows, ["inlinePath", "reportPath", "unrelated"])]
        cases = derive_cases("openclaw", {"W": rows, "K": [], "R": [], "FileWriteOperands": operands})
        self.assertEqual({c["mode"] for c in cases}, {"inline", "separate"})
        self.assertEqual(len({c["id"] for c in cases}), 2)

    def test_file_mutation_requires_the_same_store_and_a_resolved_edge(self):
        w = dict(l="tools/memory_tool_store.py:25", fn="_mutate", beta="file", sigma="replace", store="call:path")
        edge = dict(write_at=w["l"], root_call="tools/memory_tool_store.py:35", root="add", operation="_mutate",
                    via="codeql", store="call:path")
        tables = {"W": [w], "K": [], "R": [], "WritePaths": [edge]}
        self.assertEqual([c["mode"] for c in derive_cases("hermes", tables)], ["add"])
        edge["store"] = "call:other"
        self.assertEqual(derive_cases("hermes", tables), [])
        edge.update(store=w["store"], via="unique-name")
        self.assertEqual(derive_cases("hermes", tables), [])

    def test_cache_evidence_is_required_and_other_files_do_not_reuse_the_adapter(self):
        read = dict(l="another.py:10", fn="read", beta="file", store="param:path", iota_k="session-start",
                    to_llm="0", prompt_evidence="named-builder-return@builder.py:4")
        tables = {"W": [], "R": [read], "K": []}
        self.assertEqual(derive_cases("hermes", tables), [])
        read["prompt_evidence"] += "|named-builder-field-write@session.py:6"
        case, = derive_cases("hermes", tables)
        self.assertIsNone(case["adapter"])
        self.assertEqual(case["oracles"], ["O_R"])

    def test_no_compression_case_without_an_observed_trigger(self):
        comp = dict(l="agent.py:8", fn="step", callee="compact", mu_j="summary", theta_j="unknown")
        tables = {"W": [], "R": [], "K": [comp]}
        self.assertEqual(derive_cases("hermes", tables), [])
        comp["theta_j"] = "manual"
        case, = derive_cases("hermes", tables)
        self.assertEqual(case["evidence"][0]["l"], "agent.py:8")
        self.assertIsNone(case["adapter"])

    def test_history_requires_reviewed_write_and_read_on_the_same_declaration(self):
        key = "unresolved:instance:agent/memory.py:13:history"
        write = dict(l="agent/memory.py:19", fn="add", beta="ram", sigma="append", store=key)
        read = dict(l="agent/memory.py:24", fn="get", beta="ram", store=key,
                    to_llm="1", prompt_evidence="")
        tables = {"W": [write], "R": [read], "K": []}
        case, = derive_cases("researchagent", tables)
        self.assertEqual(case["adapter"], "research-history")
        self.assertEqual(derive_cases("hermes", tables), [])
        write["store"] = key.replace(":13:", ":40:")
        self.assertEqual(derive_cases("researchagent", tables), [])

    def test_manual_gateway_summary_and_native_codex_have_different_checks(self):
        rows = [
            dict(l="gateway/session_mutation_compress.py:87", fn="summarize", callee="compress"),
            dict(l="gateway/slash_commands_session.py:789", fn="lambda", callee="_compress_context"),
        ]
        tables = {"W": [], "R": [], "K": [dict(row, theta_j="manual", mu_j="summary") for row in rows]}
        cases = {case["adapter"]: case for case in derive_cases("hermes", tables)}
        self.assertEqual(cases["hermes-summary"]["oracles"], ["O_W", "O_K", "O_R"])
        self.assertEqual(cases["hermes-route"]["evidence"][0]["l"], rows[1]["l"])


if __name__ == "__main__":
    unittest.main()
