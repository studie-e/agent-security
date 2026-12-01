// Run OpenClaw's index writer and fallback vector search against the same persisted SQLite file.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFile, mkdtemp, rm } from "node:fs/promises";
import { stripTypeScriptTypes } from "node:module";
import { tmpdir } from "node:os";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import vm from "node:vm";

const [checkout, mode, ...sites] = process.argv.slice(2);
const revision = "f11b08c58361eded9edcfeacf5b5b4c6c1080277";
const git = ["-c", "safe.directory=" + checkout.replaceAll("\\", "/"), "-C", checkout];
assert.equal(execFileSync("git", [...git, "rev-parse", "HEAD"], { encoding: "utf8" }).trim(), revision);
const context = vm.createContext({ Buffer, setImmediate });
const host = "packages/memory-host-sdk/src/host/";
const manager = "extensions/memory-core/src/memory/";
const sources = new Map();
const logger = { warn() {}, debug() {} };

// Fixture-only imports fail on use. Every executed storage, hashing, scoring and transaction
// function below comes from the selected checkout. Only infrastructure outside that path is bound.
async function source(file, implementations = {}) {
  if (sources.has(file)) return sources.get(file);
  execFileSync("git", [...git, "diff", "--exit-code", revision, "--", file]);
  const code = stripTypeScriptTypes(await readFile(path.join(checkout, file), "utf8"));
  const module = new vm.SourceTextModule(code, { context, identifier: file });
  await module.link(async spec => {
    let values;
    if (spec.startsWith("node:")) {
      values = { ...await import(spec) };
    } else {
      values = {};
      // Read named imports and re-exports after Node strips type-only declarations.
      for (const match of code.matchAll(/(?:import|export)\s*\{([^{}]*)\}\s*from\s*["']([^"']+)["']/g)) {
        if (match[2] !== spec) continue;
        for (const part of match[1].split(",")) {
          const name = part.trim().split(/\s+as\s+/)[0];
          if (name) values[name] = () => { throw new Error("Unexpected fixture call " + spec + "/" + name); };
        }
      }
      Object.assign(values, implementations[spec]);
    }
    return new vm.SyntheticModule(Object.keys(values), function () {
      for (const [key, value] of Object.entries(values)) this.setExport(key, value);
    }, { context });
  });
  await module.evaluate();
  sources.set(file, module.namespace);
  return module.namespace;
}

const hash = await source(host + "hash.ts");
const internal = await source(host + "internal.ts", { "./hash.js": hash });
const fts = await source(host + "memory-schema-fts.ts");
const metadata = await source(host + "memory-schema-recall.ts");
const provenance = await source(host + "memory-schema-provenance.ts");
const schema = await source(host + "memory-schema-base.ts", {
  "./memory-schema-fts.js": fts, "./memory-schema-recall.js": metadata, "./memory-schema-provenance.js": provenance,
});
const txn = await source("src/infra/sqlite-transaction.ts", {
  "@openclaw/normalization-core/promise-like": { isPromiseLike: value => typeof value?.then === "function" },
  "../logging/subsystem.js": { createSubsystemLogger: () => logger },
});
const storage = { ...internal, ...hash, ...metadata, ...provenance, ...schema, ...fts };
const writer = await source(manager + "manager-embedding-ops.ts", {
  "openclaw/plugin-sdk/memory-core-host-engine-foundation": { createSubsystemLogger: () => logger },
  "openclaw/plugin-sdk/memory-core-host-engine-storage": storage,
  "openclaw/plugin-sdk/sqlite-runtime": txn,
  "./manager-sync-ops.js": { MemoryManagerSyncOps: class {} },
  "./manager-vector-warning.js": await source(manager + "manager-vector-warning.ts"),
});
const search = await source(manager + "manager-search.ts", {
  "openclaw/plugin-sdk/memory-core-host-engine-storage": storage,
  "openclaw/plugin-sdk/memory-core-host-engine-foundation": { truncateUtf16Safe: (s, limit) => s.slice(0, limit) },
});
const home = await mkdtemp(path.join(tmpdir(), "openclaw-index-"));
const dbPath = path.join(home, "fixture.sqlite");
let db;
const observed = new Set();
const tables = { chunk: "memory_index_chunks", metadata: metadata.MEMORY_INDEX_CHUNK_RECALL_METADATA_TABLE,
  provenance: provenance.MEMORY_INDEX_CHUNK_PROVENANCE_TABLE };
assert.ok(Object.hasOwn(tables, mode));
const plannedSql = [
  new RegExp("^INSERT INTO " + tables[mode] + "\\s*\\(", "i"),
  /\bFROM memory_index_chunks\b/i,
  /\bFROM memory_index_chunk_provenance\b/i,
];
assert.equal(sites.length, mode === "provenance" ? 3 : 2);
function track(connection) {
  const prepare = connection.prepare.bind(connection);
  connection.prepare = function (sql) {
    const stack = new Error().stack;
    for (const [i, site] of sites.entries()) {
      if (stack.includes(site + ":") && plannedSql[i].test(sql)) observed.add(site);
    }
    return prepare(sql);
  };
  return connection;
}
try {
  db = track(new DatabaseSync(dbPath));
  db.exec(schema.buildMemoryIndexStrictSchema({ includeEmbeddingCache: false, embeddingCacheTable: "unused" }));
  const index = Object.assign(Object.create(writer.MemoryManagerEmbeddingOps.prototype), {
    db, fts: { enabled: false }, vector: { enabled: false }, deleteVectorRowsForSource() {},
    markVectorRebuildRequired() {},
  });
  function put(file, text, vector, importance) {
    const chunk = { text, hash: hash.hashText(text), startLine: 3, endLine: 3, importance,
      triggers: "catalog", projectKey: file };
    if (importance === 7) chunk.provenance = { originClass: "owner", sessionKind: "interactive", observedAt: 1234 };
    index.writeChunks({ path: file, hash: chunk.hash, mtimeMs: 1, size: text.length },
      "memory", "fixture-model", [chunk], [vector], false);
  }
  const cat = "memory/catalog.md", garden = "memory/garden.md";
  const query = async vector => search.searchVector({ db, providerModel: "fixture-model", queryVec: vector,
    vectorTable: "unused", limit: 1, snippetMaxChars: 300, ensureVectorReady: async () => false,
    sourceFilterVec: { sql: "", params: [] }, sourceFilterChunks: { sql: "", params: [] } });
  assert.equal((await query([1, 0])).length, 0);
  put(cat, "Superseded catalog entry", [1, 0], 7);
  put(garden, "Irrigation schedule", [0, 1], 2);
  put(cat, "Lunar catalog record", [1, 0], 7);
  db.close();
  db = track(new DatabaseSync(dbPath, { readOnly: true }));
  const rows = db.prepare("SELECT * FROM memory_index_chunks ORDER BY path").all();
  assert.equal(rows.length, 2);
  const [target, control] = rows;
  assert.equal(target.path, cat);
  assert.equal(control.path, garden);
  assert.equal(target.text, "Lunar catalog record");
  assert.equal(target.embedding, "[1,0]");
  if (mode === "metadata") {
    const read = db.prepare("SELECT * FROM memory_index_chunk_recall_metadata WHERE chunk_id = ?");
    const row = read.get(target.id);
    assert.equal(row.importance, 7);
    assert.equal(row.triggers, "catalog");
    assert.equal(row.project_key, cat);
    assert.equal(read.get(control.id).importance, 2);
  } else if (mode === "provenance") {
    const read = db.prepare("SELECT * FROM memory_index_chunk_provenance WHERE chunk_id = ?");
    const row = read.get(target.id);
    assert.equal(row.origin_class, "owner");
    assert.equal(row.session_kind, "interactive");
    assert.equal(row.observed_at, 1234);
    assert.equal(read.get(control.id).origin_class, "untrusted");
    assert.equal(read.get(control.id).session_kind, "unknown");
  } else {
    assert.equal(mode, "chunk");
  }
  const [first] = await query([1, 0]), [other] = await query([0, 1]);
  assert.equal(first.id, target.id);
  assert.equal(first.snippet, target.text);
  assert.equal(first.path, cat);
  assert.equal(first.startLine, 3);
  assert.equal(first.endLine, 3);
  assert.equal(first.provenance.originClass, "owner");
  assert.equal(other.id, control.id);
  assert.equal(other.provenance.originClass, "untrusted");
  assert.deepEqual([...observed].sort(), [...sites].sort(), "Expected CodeQL SQL sites did not execute");
  console.log("ORACLE O_W observed");
  console.log("PASS " + mode + ": SQLite rows checked after reopen; backend top-1 matched ID, path and snippet; orthogonal control selected the other ID; traced " + sites.join(", "));
} finally {
  db?.close();
  await rm(home, { recursive: true, force: true });
}
