import javascript
import semmle.javascript.ApiGraphs
import semmle.javascript.dataflow.TaintTracking

string location(DataFlow::Node n) {
  result = n.getLocation().getFile().getRelativePath() + ":" + n.getLocation().getStartLine()
}
string owner(DataFlow::InvokeNode c) {
  if exists(c.getEnclosingFunction().getName()) then result = c.getEnclosingFunction().getName()
  else result = "<module-or-anonymous>"
}
API::Node fsApi() {
  result = API::moduleImport(["fs", "node:fs", "fs/promises", "node:fs/promises"])
  or result = API::moduleImport(["fs", "node:fs"]).getMember("promises")
}
string storeKey(DataFlow::Node path) {
  if exists(path.getStringValue()) then result = "lit:" + path.getStringValue()
  else if exists(path.getALocalSource().getStringValue()) then result = "lit:" + path.getALocalSource().getStringValue()
  else result = "unresolved:" + location(path)
}
API::Node sqliteConstructor() {
  result = API::moduleImport("node:sqlite").getMember("DatabaseSync")
  or result = API::moduleImport("better-sqlite3")
  or result = API::moduleImport("better-sqlite3").getMember("default")
}
predicate sqlOperation(API::CallNode c, API::CallNode prepared, API::NewNode db, string sql) {
  db = sqliteConstructor().getAnInstantiation() and
  prepared = db.getInstance().getMember("prepare").getACall() and
  sql = prepared.getArgument(0).getStringValue() and
  c = prepared.getReturn().getMember(["run", "all", "get", "iterate"]).getACall()
}
string sqlKey(API::CallNode c) {
  exists(API::CallNode p, API::NewNode db, string sql, string table |
    sqlOperation(c, p, db, sql) and
    table = sql.regexpCapture("(?is).*?\\b(?:from|into|update)\\s+([a-zA-Z_][a-zA-Z_0-9]*).*", 1) |
    result = "db:" + storeKey(db.getArgument(0)) + ":table:" + table.toLowerCase())
}
predicate sqlWrite(API::CallNode c) {
  exists(string sql | sqlOperation(c, _, _, sql) and
    sql.regexpMatch("(?is)\\s*(insert|update|replace)\\b.*"))
}
predicate sqlRead(API::CallNode c) {
  exists(string sql | sqlOperation(c, _, _, sql) and sql.regexpMatch("(?is)\\s*select\\b.*"))
}
class Write extends API::CallNode {
  Write() { this = fsApi().getMember(["writeFile", "writeFileSync", "appendFile", "appendFileSync"]).getACall() or sqlWrite(this) }
  DataFlow::Node data() { if sqlWrite(this) then result = this.getArgument(_) else result = this.getArgument(1) }
  string key() { if exists(sqlKey(this)) then result = sqlKey(this) else if sqlOperation(this, _, _, _) then result = "unresolved:" + location(this) else result = storeKey(this.getArgument(0)) }
  string backend() { if sqlOperation(this, _, _, _) then result = "sql" else result = "file" }
  string mode() {
    if sqlWrite(this) then result = "unknown"
    else if this = fsApi().getMember(["appendFile", "appendFileSync"]).getACall()
    then result = "append"
    else if not exists(this.getArgument(2)) or this.getArgument(2).asExpr() instanceof StringLiteral
    then result = "replace" else result = "unknown"
  }
}
class Read extends API::CallNode {
  Read() { this = fsApi().getMember(["readFile", "readFileSync"]).getACall() or sqlRead(this) }
  string key() { if exists(sqlKey(this)) then result = sqlKey(this) else if sqlOperation(this, _, _, _) then result = "unresolved:" + location(this) else result = storeKey(this.getArgument(0)) }
  string backend() { if sqlOperation(this, _, _, _) then result = "sql" else result = "file" }
  DataFlow::Node value() {
    // Synchronous return, fulfilled promise value, or Node-style callback data.
    result = this and this = fsApi().getMember("readFileSync").getACall()
    or result = this.getReturn().getPromised().asSource()
    or result = this and sqlRead(this)
    or result = this.getCallback(1).getParameter(1)
    or result = this.getCallback(2).getParameter(1)
  }
}
class Delete extends API::CallNode {
  Delete() { this = fsApi().getMember(["unlink", "unlinkSync", "rm", "rmSync"]).getACall()
    or exists(string sql | sqlOperation(this, _, _, sql) and sql.regexpMatch("(?is)\\s*delete\\s+from\\b.*")) }
  string key() { if exists(sqlKey(this)) then result = sqlKey(this) else if sqlOperation(this, _, _, _) then result = "unresolved:" + location(this) else result = storeKey(this.getArgument(0)) }
  string backend() { if sqlOperation(this, _, _, _) then result = "sql" else result = "file" }
}
API::Node openAIClient() {
  result = API::moduleImport("openai").getInstance()
  or result = API::moduleImport("openai").getMember(["default", "OpenAI", "AzureOpenAI"]).getInstance()
}
class Llm extends DataFlow::CallNode {
  Llm() {
    this = openAIClient().getMember("chat").getMember("completions").getMember("create").getACall()
    or this = openAIClient().getMember("responses").getMember("create").getACall()
    or this = API::moduleImport("@anthropic-ai/sdk").getInstance().getMember("messages").getMember(["create", "stream"]).getACall()
    or this = API::moduleImport("@anthropic-ai/sdk").getMember(["default", "Anthropic"]).getInstance().getMember("messages").getMember(["create", "stream"]).getACall()
    or this = API::moduleImport("ai").getMember(["generateText", "streamText", "generateObject", "streamObject"]).getACall()
    or this = API::moduleImport("ollama").getMember(["chat", "generate"]).getACall()
    or this = API::moduleImport("@mariozechner/pi-ai").getMember(["completeSimple", "streamSimple", "complete", "stream"]).getACall()
  }
}
predicate calls(Function caller, Function callee) {
  exists(DataFlow::CallNode c | c.getEnclosingFunction() = caller and c.getACallee() = callee)
}
predicate leadsToLlm(Function f) {
  exists(Llm l | l.getEnclosingFunction() = f)
  or exists(Function next | calls(f, next) and leadsToLlm(next))
}
class Compress extends DataFlow::CallNode {
  Compress() {
    this.getCalleeName().regexpMatch("(?i).*(compress|compact|summari[sz]e|condens|consolidat|distill).*") and
    leadsToLlm(this.getACallee())
  }
  string trigger() {
    exists(int i, string prop | prop = ["trigger", "reason", "event"] |
      result = "trigger:" + this.getOptionArgument(i, prop).getStringValue())
  }
  string theta() {
    if exists(int i | this.getOptionArgument(i, "force").asExpr().(BooleanLiteral).getValue() = "true") then result = "manual"
    else if exists(this.trigger()) then result = this.trigger()
    else result = "unknown"
  }
}
DataFlow::Node llmInput(Llm l) {
  result = l.(API::CallNode).getParameter(0).getMember(["input", "prompt", "system"]).asSink()
  or result = l.(API::CallNode).getParameter(0).getMember("messages").getArrayElement().getMember("content").asSink()
  or result = l.(API::CallNode).getParameter(0).getMember("messages").getArrayElement().getMember("content").getArrayElement().getMember("text").asSink()
  // pi-ai style: completeSimple(model, context, options) where context carries systemPrompt/messages
  or (
    l = API::moduleImport("@mariozechner/pi-ai").getMember(["completeSimple", "streamSimple", "complete", "stream"]).getACall() and
    (
      result = l.(API::CallNode).getParameter(1).asSink()
      or result = l.(API::CallNode).getParameter(1).getMember(["systemPrompt", "prompt"]).asSink()
      or result = l.(API::CallNode).getParameter(1).getMember("messages").getArrayElement().getMember("content").asSink()
      or result = l.(API::CallNode).getParameter(1).getMember("messages").getArrayElement().getMember("content").getArrayElement().getMember("text").asSink()
    )
  )
}
module ReadConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) { exists(Read r | n = r.value()) }
  predicate isSink(DataFlow::Node n) {
    exists(Llm l | n = llmInput(l))
  }
}
module ReadFlow = TaintTracking::Global<ReadConfig>;
/** Only these key constructors carry a known file or database path. */
bindingset[key]
predicate resolvedStoreKey(string key) {
  key.matches("lit:%") or key.matches("db:lit:%:table:%")
}
// Separate sink families so read-to-model queries do not build write-path relations.
// Restrict StoreFlow taint to resolved static keys to prevent combinatorial explosion on large codebases.
module ReadWriteConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) {
    exists(Read r | n = r.value() and resolvedStoreKey(r.key()))
  }
  predicate isSink(DataFlow::Node n) {
    exists(Write w | n = w.data() and resolvedStoreKey(w.key()))
  }
}
module ReadWriteFlow = TaintTracking::Global<ReadWriteConfig>;
// No name-based sanitizers or guessed authorization barriers.
