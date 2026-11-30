// Exercise the checked-out tool, matching algorithm, path resolution and disk readback.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs/promises";
import { stripTypeScriptTypes } from "node:module";
import { tmpdir } from "node:os";
import path from "node:path";
import vm from "node:vm";

const [checkout, site, mode] = process.argv.slice(2);
const [filename, line] = site.split(":");
const git = ["-c", "safe.directory=" + checkout.replaceAll("\\", "/"), "-C", checkout];
const revision = "f11b08c58361eded9edcfeacf5b5b4c6c1080277";
assert.equal(execFileSync("git", [...git, "rev-parse", "HEAD"], { encoding: "utf8" }).trim(), revision);
const context = vm.createContext({ Buffer, TextDecoder });
const loaded = new Map();
const sourceFiles = [];
let writes = 0;
const ui = class {};
const unused = () => { throw new Error("unexpected UI call"); };
const fixtures = {
  "@earendil-works/pi-tui": { Text: ui, Box: ui, Spacer: ui, Container: ui },
  "@openclaw/normalization-core/utf16-slice": { truncateUtf16Safe: unused },
  "@openclaw/normalization-core": { expectDefined: value => { assert.notEqual(value, undefined); return value; } },
  typebox: { Type: new Proxy({}, { get: () => () => ({}) }) },
  diff: { createPatch: () => "", structuredPatch: () => ({ hunks: [] }), FILE_HEADERS_ONLY: {} },
  "../../../infra/errors.js": { isMissingPathError: e => e.code === "ENOENT" },
  "../../modes/interactive/components/keybinding-hints.js": { keyHint: unused },
  "../../modes/interactive/components/diff.js": { renderDiff: unused },
  "../../modes/interactive/theme/theme.js": { getLanguageFromPath: unused, highlightCode: unused },
  "../../tools/common.js": { textResult: (text, details) => ({ text, details }) },
  "./render-utils.js": { invalidArgText: unused, normalizeDisplayText: unused, replaceTabs: unused,
    shortenPath: unused, str: unused },
  "./tool-definition-wrapper.js": { wrapToolDefinition: unused },
  "../../../shared/global-singleton.js": { resolveGlobalMap: () => new Map() },
};
async function load(name, parent = "") {
  const native = name.startsWith("node:");
  const file = !native && !Object.hasOwn(fixtures, name);
  const id = file ? path.posix.join(path.posix.dirname(parent), name).replace(/\.js$/, ".ts") : name;
  if (loaded.has(id)) return loaded.get(id);
  let module;
  if (file) {
    sourceFiles.push(id);
    const code = await fs.readFile(path.join(checkout, id), "utf8");
    module = new vm.SourceTextModule(stripTypeScriptTypes(code), { context, identifier: id });
  } else {
    const exports = native ? { ...await import(name) } : fixtures[name];
    if (name === "node:fs/promises") {
      exports.writeFile = async (...args) => {
        assert.ok(new Error().stack.includes(filename + ":" + line + ":"));
        writes++;
        return fs.writeFile(...args);
      };
    }
    module = new vm.SyntheticModule(Object.keys(exports), function () {
      for (const [key, value] of Object.entries(exports)) this.setExport(key, value);
    }, { context });
  }
  loaded.set(id, module);
  return module;
}
const target = await load(filename);
await target.link((name, parent) => load(name, parent.identifier));
execFileSync("git", [...git, "diff", "--exit-code", revision, "--", ...sourceFiles]);
await target.evaluate();
const home = await fs.mkdtemp(path.join(tmpdir(), "openclaw-tool-"));
try {
  const file = "MEMORY.md";
  const absolute = path.join(home, file);
  const before = "Catalog entry: blue\nPreserved note\n";
  const after = before.replace("blue", "green");
  await fs.writeFile(absolute, before);
  const write = mode === "write";
  const tool = write ? target.namespace.createWriteToolDefinition(home) : target.namespace.createEditToolDefinition(home);
  const args = (from, to) => write ? { path: file, content: to } :
    { path: file, edits: [{ oldText: from, newText: to }] };
  const control = await tool.execute("control", args("blue", write ? before : "blue"));
  assert.equal(control.details.changed, false);
  assert.equal(writes, 0);
  const changed = await tool.execute("changed", args("blue", write ? after : "green"));
  assert.equal(changed.details.changed, true);
  assert.equal(writes, 1);
  assert.equal(await fs.readFile(absolute, "utf8"), after);
  console.log("ORACLE O_W observed");
  console.log("PASS " + site + ": " + mode + " executed on MEMORY.md, no-op skipped sink, changed bytes read back");
} finally {
  await fs.rm(home, { recursive: true, force: true });
}
