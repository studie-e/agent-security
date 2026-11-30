// Execute the selected TS writer and its Markdown implementation in an isolated module graph.
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import { stripTypeScriptTypes } from "node:module";
import { tmpdir } from "node:os";
import { randomUUID } from "node:crypto";
import vm from "node:vm";
import { execFileSync } from "node:child_process";

const [checkout, site, mode] = process.argv.slice(2);
const [filename, line] = site.split(":");
const revision = "f11b08c58361eded9edcfeacf5b5b4c6c1080277";
const markdown = "src/plugin-sdk/memory-host-markdown.ts";
const git = ["-c", "safe.directory=" + checkout.replaceAll("\\", "/"), "-C", checkout];
assert.equal(execFileSync("git", [...git, "rev-parse", "HEAD"], { encoding: "utf8" }).trim(), revision);
execFileSync("git", [...git, "diff", "--exit-code", revision, "--", filename, markdown]);
const context = vm.createContext({});
const workspace = await fs.mkdtemp(path.join(tmpdir(), "openclaw-dream-"));
const marker = randomUUID();
let selectedWrites = 0;

function fixture(exports) {
  return new vm.SyntheticModule(Object.keys(exports), function () {
    for (const [name, value] of Object.entries(exports)) this.setExport(name, value);
  }, { context });
}
async function source(file) {
  const code = await fs.readFile(path.join(checkout, file), "utf8");
  return new vm.SourceTextModule(stripTypeScriptTypes(code), { context, identifier: file });
}
try {
  const target = await source(filename);
  const modules = {
    "node:fs/promises": fixture({ default: { ...fs, async writeFile(...args) {
      if (new Error().stack.includes(filename + ":" + line + ":")) selectedWrites++;
      await fs.writeFile(...args);
    } } }),
    "node:path": fixture({ default: path }),
    "openclaw/plugin-sdk/memory-host-markdown": await source(markdown),
    "openclaw/plugin-sdk/memory-core-host-status": fixture({ formatMemoryDreamingDay: () => "2026-12-01" }),
    "openclaw/plugin-sdk/memory-host-events": fixture({ appendMemoryHostEvent: async () => {} }),
    "./time.js": fixture({ resolveMemoryCoreNowMs: n => n, resolveMemoryCoreTimestamp: n => new Date(n).toISOString() }),
    "./dreaming-dreams-file.js": fixture({ updateDeepDreamsFile: async () => "fixture-DREAMS.md" }),
  };
  await target.link(name => modules[name]);
  await target.evaluate();
  const deep = mode === "deep";
  const daily = path.join(workspace, "memory", "2026-12-01.md");
  await fs.mkdir(path.dirname(daily), { recursive: true });
  await fs.writeFile(daily, "Original operator note\n");
  const params = { workspaceDir: workspace, phase: deep ? "deep" : "light", nowMs: 1796083200000 };
  async function write(body, storageMode) {
    const fn = deep ? target.namespace.writeDeepDreamingReport : target.namespace.writeDailyDreamingPhaseBlock;
    return fn({ ...params, bodyLines: [body], storage: { mode: storageMode, separateReports: false } });
  }
  const storage = deep ? "separate" : mode;
  await write("control", storage === "inline" ? "separate" : "inline");
  assert.equal(selectedWrites, 0);
  await write("old catalog record", storage);
  const result = await write(marker, storage);
  const output = deep ? result : mode === "inline" ? result.inlinePath : result.reportPath;
  const content = await fs.readFile(output, "utf8");
  assert.equal(selectedWrites, 2);
  assert.ok(content.includes(marker) && !content.includes("old catalog record"));
  assert.ok((await fs.readFile(daily, "utf8")).includes("Original operator note"));
  console.log("ORACLE O_W observed");
  console.log(`PASS ${site}: selected write observed in ${mode} mode, replacement and control verified`);
} finally {
  await fs.rm(workspace, { recursive: true, force: true });
}
