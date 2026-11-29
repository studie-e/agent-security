# JavaScript and TypeScript memory analysis

This pack analyzes source without installing or starting the target application. It is a separate implementation, not Python queries pointed at TypeScript.

## Run

From the repository root:

```powershell
.\run-js.ps1 -Src '..\openclaw' -Out 'results/openclaw_js' -Python 'C:\path\to\python.exe'
```

The bundled CodeQL CLI and libraries are used. Default RAM is 2700 MB and one thread. Use a new output directory for each fresh database. To reuse an existing database, explicitly supply `-Database <path>`. `run-status.json` records progress; only `state: complete` means CSV decoding and aggregation have succeeded. Query hashes record the analyzed rule version.

The extraction configuration excludes test/spec files, test/fixture directories, node_modules and common build outputs. This exclusion is shared across projects. Existing databases keep their original extraction scope.

## Coverage

- Node fs and fs/promises imports (including node: prefixes, aliases and API-graph-resolved wrappers): file read/write/append/delete calls.
- Promise/await reads, synchronous reads and Node error-first read callbacks.
- Literal prepared SQL on node:sqlite DatabaseSync and better-sqlite3: SELECT and INSERT/UPDATE/REPLACE, plus DELETE candidates. Table extraction covers simple unquoted identifiers; dynamic queries and other SQL dialects are not exhaustive.
- OpenAI, Anthropic, Vercel AI SDK and Ollama call boundaries, recognized by package/API identity.
- Compression candidates require both a generic compression-related name and a CodeQL-resolved call chain to a modeled LLM call. Explicit trigger/reason/event metadata and force=true are preserved. No numeric threshold is guessed.
- Content taint from reads to model arguments and writes; model-result-to-write origins.
- Structural paths use CodeQL call resolution. No project-name or unique-method-name fallback is introduced.

## Outputs and limits

`W.csv`, `R.csv`, `K.csv`, `Omega.csv`, `StoreFlow.csv`, `ReadPaths.csv`, `WritePaths.csv`, `Structure.csv`, and `A.json`.

Only resolved store identities participate in memory-store aggregation. Unknown path expressions have location-scoped identifiers and are not merged as a shared `?` store. SQL identities include the database path and table.

Authentication, C1-C4, trust filters, deletion reachability and some trigger contexts remain unknown. `Lambda`, `Lambda_prime`, `Delta`, `Gamma` and `Omega` in A are null rather than fabricated. `Delta_observed` describes only the detected read-to-LLM stores; it is not a complete architectural classification. A zero to_llm means no path was established, not proof of absence.

Unmodeled cases include vector databases, dynamic SQL, atomic file rename identities, arbitrary plugin dispatch, reflective forwarding and SDKs outside the listed API models. No runtime code is executed by the queries. String-matching compression is heuristic, not a security finding. The implementation has not been evaluated on an independent held-out agent.

## Tests

```powershell
.\run-js.ps1 -Src testagent-js -Out results/js-fixture-new -Python 'C:\path\to\python.exe'
python check-js.py results/js-fixture-new
```

The fixture checks API identity against similarly named unrelated methods, promise/callback reads into LLM calls, SQL prepared bindings, explicit compression triggers, physical delete candidates, read-to-write flow, and unknown-safe aggregation.
