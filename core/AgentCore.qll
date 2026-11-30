/**
 * AgentCore.qll — lõi tổng quát để trích xuất W, K, R, A từ mã nguồn agent Python.
 *
 * Nguyên tắc: không dùng tên riêng của bất kỳ agent nào. Lõi chỉ dựa trên
 *   (a) primitive I/O của ngôn ngữ và thư viện phổ biến (mô hình sẵn của CodeQL + SDK LLM/vector DB),
 *   (b) dấu hiệu cấu trúc (hình dạng API, lời gọi đăng ký tool, annotation kiểu),
 *   (c) định nghĩa ngữ nghĩa (kho bộ nhớ = kho được ghi và đọc lại vào input LLM),
 *   (d) từ vựng động từ chung (compress, summarize, remove, ...), gom ở mục 0.
 * Phần cần riêng cho từng agent (nếu có) đặt trong file mô hình riêng, không sửa file này.
 */

import python
import semmle.python.ApiGraphs
import semmle.python.Concepts
import semmle.python.GuardedControlFlow
import semmle.python.dataflow.new.DataFlow
import semmle.python.dataflow.new.TaintTracking
import semmle.python.dataflow.new.RemoteFlowSources
private import TupleArguments
private import semmle.python.dataflow.new.internal.DataFlowDispatch as Dispatch

/* ======================================================================
 * 0. Từ vựng chung và mô hình thư viện (không phụ thuộc agent)
 * ==================================================================== */
/** Số định nghĩa tối đa để nối lời gọi method không resolve được theo tên (đánh đổi độ phủ / nhiễu) */
int maxNameTargets() { result = 1 }

string vectorModule() {
  result = ["chromadb", "qdrant_client", "pinecone", "weaviate", "lancedb", "faiss", "pymilvus", "pgvector"]
}

string authPattern() {
  result = "(?i).*(authenticat|verify_token|check_auth|require_auth|login_required|verify_api_key|check_permission|is_authorized|require_user|current_user).*"
}

/** Bộ lọc độ tin cậy / nguồn gốc (không tính redact, format, truncate) */
string filterPattern() {
  result = "(?i).*(sanitiz|sanitis|validat|escape|provenance|is_trusted|trust|threat|injection|guardrail|moderat).*"
}

string compressNamePattern() { result = "(?i).*(compress|compact|summari[sz]e|condens|consolidat|distill).*" }

/** API nén dữ liệu nhị phân của thư viện chuẩn, không phải nén ngữ cảnh */
string binaryCompressModule() { result = ["zlib", "gzip", "bz2", "lzma", "zstandard", "zstd", "brotli", "lz4", "snappy"] }

string thresholdNamePattern() { result = "(?i)(.*_)?(threshold|limit|budget|max|window|ceiling|cap|pressure|count)(_.*)?" }

string timeNamePattern() { result = "(?i)(.*_)?(idle|elapsed|seconds|interval|timeout|time|ts|age)(_.*)?" }

string deleteVerbPattern() { result = "(?i)^_?(remove|delete|forget|evict|purge|prune|clear|reset|drop|expire).*" }

string initNamePattern() { result = "(?i)(__init__|.*(^|_)init(iali[sz]e)?(_|$).*|.*setup.*|.*bootstrap.*|.*session_start.*|.*on_start.*)" }

string rebuildNamePattern() { result = "(?i).*(invalidate|refresh|rebuild|reload).*" }

string pathParamPattern() { result = "(?i)^(path|file|filename|filepath|file_path|dest|destination|target_path|fname|out_path|p)$" }

string memToolPattern() { result = "(?i).*(memory|memorize|remember|save_fact|add_note|knowledge).*" }

string explicitCmdPattern() { result = "(?is)\\s*/?(remember|memorize|save|note)\\b.*" }

/** Chính sách lưu giữ trong prompt (bất kỳ literal nào trong mã) */
string retentionPolicyPattern() {
  result = "(?is).*(use the memory tool|save (it |this |that )?to (your )?memory|proactively (save|remember|store)|remember (the )?user'?s? (preferences|facts)|store .* in (long-term )?memory|should (this|it) be (remembered|saved)).*"
}

string skillPattern() { result = "(?i).*(skill|procedure|playbook|workflow|recipe).*" }

/* ======================================================================
 * 1. Tiện ích và call graph mở rộng
 * ==================================================================== */
string calleeName(Call c) {
  result = c.getFunc().(Name).getId()
  or
  result = c.getFunc().(Attribute).getName()
}

/** Giá trị đối số từ khoá `name` của lời gọi */
Expr kwArg(Call c, string name) { exists(Keyword k | k = c.getAKeyword() and k.getArg() = name and result = k.getValue()) }

string literalIn(Expr e) { result = e.getASubExpression*().(StringLiteral).getText() }

Class classNamed(string n) { result.getName() = n }

/** Tên lớp trong repo xuất hiện trong annotation của tham số (kể cả Optional[C], "C", C | None) */
string annotatedClass(Parameter p) {
  exists(Expr a | a = p.getAnnotation().getASubExpression*() |
    result = a.(Name).getId() or result = a.(StringLiteral).getText()
  ) and
  exists(classNamed(result))
}

/** Lớp được gán cho một thuộc tính tên `a` ở bất kỳ đâu: X.a = C(...) */
string attrAssignedClass(string a) {
  exists(AssignStmt s, Attribute t, Call c |
    t = s.getATarget() and t.getName() = a and c = s.getValue() and
    result = c.getFunc().(Name).getId() and exists(classNamed(result))
  )
}

Function methodOf(string cls, string m) { result = classNamed(cls).getAMethod() and result.getName() = m }

/** Cạnh gọi bổ sung cho lời gọi method mà CodeQL không resolve (do kiểu động) */
predicate fallbackEdgeKind(CallNode c, Function f, string kind) {
  not Dispatch::resolveCall(c, _, _) and
  exists(Attribute fn, string m | fn = c.getNode().getFunc() and m = fn.getName() |
    kind = "annotation" and exists(Parameter p |
      fn.getObject().(Name).getVariable() = p.getVariable() and f = methodOf(annotatedClass(p), m)
    )
    or
    kind = "attr-assign" and f = methodOf(attrAssignedClass(fn.getObject().(Attribute).getName()), m)
    or
    // tên method duy nhất trong toàn repo (heuristic dựng call graph cho ngôn ngữ động)
    kind = "unique-name" and not m.regexpMatch("__.*__") and
    f.getName() = m and f.isMethod() and
    (if m.regexpMatch(compressNamePattern()) then strictcount(Function g | g.getName() = m and g.isMethod()) <= 3 else strictcount(Function g | g.getName() = m and g.isMethod()) <= maxNameTargets())
    or
    // self.m(...) / cls.m(...): method của lớp bao quanh (kể cả staticmethod, classmethod)
    kind = "self" and exists(Function encl, Class cls |
      encl = c.getScope() and cls = encl.getScope() and
      fn.getObject().(Name).getVariable() = encl.getArg(0).getVariable() and
      f = cls.getAMethod() and f.getName() = m
    )
  )
}

predicate fallbackEdge(CallNode c, Function f) { fallbackEdgeKind(c, f, _) }
/** Finite local handler maps: targets must be bound methods in the actual dictionary. */
predicate localDispatchEdge(CallNode c, Function target) {
  exists(Subscript indexed, DataFlow::Node mapping, Dict handlers, Attribute method,
         Function owner, Class cls |
    indexed = c.getNode().getFunc() and mapping.asExpr() = indexed.getObject() and
    mapping.getALocalSource().asExpr() = handlers and method = handlers.getAValue() and
    owner = c.getScope() and owner.getScope() = cls and
    method.getObject().(Name).getVariable() = owner.getArg(0).getVariable() and
    target = cls.getAMethod() and target.getName() = method.getName())
}
/** Verified importlib/getattr resolver, parameter positions retained. */
predicate reflectiveResolver(Function resolver, int modulePos, int namePos) {
  exists(API::CallNode lookup, API::CallNode imported, Parameter mp, Parameter np |
    lookup = API::builtin("getattr").getACall() and lookup.getScope() = resolver and
    imported = API::moduleImport("importlib").getMember("import_module").getACall() and
    lookup.getArg(0) = imported and
    imported.getArg(0).asExpr().(Name).getVariable() = mp.getVariable() and
    lookup.getArg(1).asExpr().(Name).getVariable() = np.getVariable() and
    mp = resolver.getArg(modulePos) and np = resolver.getArg(namePos))
}
predicate forwardingFactory(Function factory, int modulePos, int namePos) {
  exists(Function inner, Function resolver, CallNode resolve, Call invoke, int mi, int ni,
         Parameter mp, Parameter np, Return ret |
    inner.getScope() = factory and resolve.getScope() = inner and
    Dispatch::resolveCall(resolve, resolver, _) and reflectiveResolver(resolver, mi, ni) and
    invoke.getFunc() = resolve.getNode() and invoke.getScope() = inner and
    resolve.getArg(mi).getNode().(Name).getVariable() = mp.getVariable() and
    resolve.getArg(ni).getNode().(Name).getVariable() = np.getVariable() and
    mp = factory.getArg(modulePos) and np = factory.getArg(namePos) and
    ret.getScope() = factory and ret.getValue().getASubExpression*().(Name).getId() = inner.getName())
}
predicate literalForwardBinding(Class cls, string member, Function target) {
  exists(AssignStmt binding, Name method, CallNode make, Function factory,
         int mi, int ni, string mod, string name |
    binding.getScope() = cls and method = binding.getATarget() and
    make.getNode() = binding.getValue() and Dispatch::resolveCall(make, factory, _) and
    forwardingFactory(factory, mi, ni) and
    mod = make.getArg(mi).getNode().(StringLiteral).getText() and
    name = make.getArg(ni).getNode().(StringLiteral).getText() and
    target.getScope() instanceof Module and target.getName() = name and
    (target.getLocation().getFile().getRelativePath() = mod.replaceAll(".", "/") + ".py"
     or target.getLocation().getFile().getRelativePath() = mod.replaceAll(".", "/") + "/__init__.py") and
    member = method.getId())
}

predicate literalForwardEdge(CallNode c, Function target) {
  exists(Class cls, Attribute access, Function owner |
    access = c.getNode().getFunc() and literalForwardBinding(cls, access.getName(), target) and
    owner = c.getScope() and owner.getScope() = cls and
    access.getObject().(Name).getVariable() = owner.getArg(0).getVariable())
}
string edgeKind(CallNode c, Function f) {
  Dispatch::resolveCall(c, f, _) and result = "codeql"
  or fallbackEdgeKind(c, f, result)
  or literalForwardEdge(c, f) and result = "literal-forwarder"
  or localDispatchEdge(c, f) and result = "local-dispatch"
}
predicate edge(CallNode c, Function f) { exists(edgeKind(c, f)) }

predicate calls(Function a, Function b) { exists(CallNode c | c.getScope() = a and edge(c, b)) }


predicate isStaticMethod(Function f) { f.getADecorator().(Name).getId() = "staticmethod" }

/** Tham số self/cls thật sự (không tính tham số đầu của staticmethod) */
predicate isReceiverParam(Parameter p) {
  exists(Function f | p = f.getArg(0) and f.isMethod() and not isStaticMethod(f))
}

/** Node đối số tại call c ứng với tham số `p` của hàm f (xử lý self/cls cho method) */
ControlFlowNode argFor(CallNode c, Function f, Parameter p) {
  edge(c, f) and p = f.getAnArg() and
  (
    result = c.getArgByName(p.getName())
    or
    literalForwardEdge(c, f) and
    (p.getPosition() = 0 and result = c.getFunction().(AttrNode).getObject()
     or p.getPosition() > 0 and result = c.getArg(p.getPosition() - 1))
    or
    exists(int off | not literalForwardEdge(c, f) and
      (if isReceiverParam(f.getArg(0)) and (c.getFunction() instanceof AttrNode or localDispatchEdge(c,f)) then off = 1 else off = 0) and
      result = c.getArg(p.getPosition() - off)
    )
  )
}

/** Bước luồng qua các cạnh gọi bổ sung (đối số -> tham số, return -> kết quả gọi) */
predicate fallbackFlowStep(DataFlow::Node a, DataFlow::Node b) {
  exists(CallNode c, Function f | (fallbackEdge(c, f) or literalForwardEdge(c,f) or localDispatchEdge(c,f)) and pathEdge(c, f) |
    exists(Parameter p |
      not isReceiverParam(p) and
      a.asCfgNode() = argFor(c, f, p) and
      b.(DataFlow::ParameterNode).getParameter() = p
    )
    or
    exists(Return r | r.getScope() = f and a.asExpr() = r.getValue() and b.asCfgNode() = c)
  )
}

/* ======================================================================
 * 2. Lời gọi LLM: nhận theo hình dạng API, không theo cách tạo client
 * ==================================================================== */
class LlmApiCall extends DataFlow::CallCfgNode {
  LlmApiCall() {
    exists(Attribute f, string m | f = this.asExpr().(Call).getFunc() and m = f.getName() |
      // OpenAI và mọi API tương thích (Azure, Groq, DeepSeek, ...): *.chat.completions.create, *.responses.create
      // Anthropic: *.messages.create
      m = ["create", "acreate", "stream", "parse"] and
      f.getObject().(Attribute).getName() = ["completions", "responses", "messages"]
      or
      // Google GenAI: *.models.generate_content
      m = ["generate_content", "generate_content_stream"]
      or
      m = ["completion", "acompletion"] and f.getObject().(Name).getId() = "litellm"
      or
      m = ["chat", "generate"] and f.getObject().(Name).getId() = "ollama"
    )
  }
}

/** f chứa, trực tiếp hoặc bắc cầu, một lời gọi LLM (khả đạt ngược từ các lời gọi LLM) */
predicate llmReaching(Function f) {
  exists(LlmApiCall l | l.getScope() = f)
  or
  exists(Function g | calls(f, g) and llmReaching(g))
}

/** Mọi node đầu vào của lời gọi LLM: đối số vị trí, đối số có tên, *args và **kwargs */
DataFlow::Node llmInput(LlmApiCall l) {
  result = l.getArg(_) or
  result = l.getArgByName(_) or
  result.asExpr() = l.asExpr().(Call).getKwargs() or
  result.asExpr() = l.asExpr().(Call).getStarargs()
}

predicate reachesLlm(CallNode c) {
  c = any(LlmApiCall l).asCfgNode()
  or
  exists(Function f | edge(c, f) and llmReaching(f))
}

/* ======================================================================
 * 3. Tool, entry point, vòng lặp agent
 * ==================================================================== */
predicate isToolFunction(Function f) {
  // decorator: @tool, @function_tool, @mcp.tool(), @server.tool, @register_tool
  exists(Expr d | d = f.getADecorator() |
    d.(Name).getId().regexpMatch("(?i)(tool|function_tool|register_tool)") or
    d.(Attribute).getName().regexpMatch("(?i)(tool|register_tool)") or
    d.(Call).getFunc().(Attribute).getName().regexpMatch("(?i)(tool|register_tool)") or
    d.(Call).getFunc().(Name).getId().regexpMatch("(?i)(tool|function_tool|register_tool)")
  )
  or
  // lời gọi đăng ký: register(name=..., schema=..., handler=<f hoặc lambda>)
  exists(Call reg, Expr h |
    h = kwArg(reg, ["handler", "func", "function", "fn", "callback", "implementation", "coroutine"]) and
    exists(kwArg(reg, ["name", "schema", "description", "parameters", "args_schema", "input_schema"]))
  |
    h.(Lambda).getInnerScope() = f
    or
    h.(Name).getId() = f.getName() and f.getScope() instanceof Module
  )
  or
  // registry dạng dict/list: TOOLS = {"x": x, ...}
  exists(AssignStmt a, Name ref |
    a.getATarget().(Name).getId().regexpMatch("(?i).*(tools?|registry|functions)$") and
    a.getValue().getAChildNode*() = ref and ref.getId() = f.getName() and f.getScope() instanceof Module
  )
}

predicate toolReach(Function g) { isToolFunction(g) or exists(Function f | toolReach(f) and calls(f, g)) }

predicate viaTool(ControlFlowNode n) { toolReach(n.getScope()) }

predicate isEntryFunction(Function f) {
  exists(Expr d | d = f.getADecorator() |
    d.(Call).getFunc().(Attribute).getName().regexpMatch("(?i)(route|get|post|put|patch|delete|websocket|on_message|command|event)")
  )
  or
  f.getName() = "main"
}

class AgentLoop extends Stmt {
  AgentLoop() {
    (this instanceof While or this instanceof For) and
    exists(CallNode c | this.contains(c.getNode()) and reachesLlm(c))
  }
}

/* ======================================================================
 * 4. Định danh kho: suy từ nguồn gốc của đường dẫn
 * ==================================================================== */
bindingset[s]
private string lastPart(string s) { result = s.regexpCapture(".*?([^/\\\\]+)$", 1) }

/** Khoá kho từ một biểu thức đường dẫn (tối đa 3 lớp Path(...)/join/"/") */
string pathKeyExpr(Expr e, int d) {
  d in [0 .. 3] and
  (
    result = "lit:" + e.(StringLiteral).getText()
    or
    // Path(x) / "MEMORY.md", os.path.join(dir, "x.json"): lấy literal cuối
    exists(BinaryExpr b | b = e and result = pathKeyExpr(b.getRight(), d + 1))
    or
    exists(Call c | c = e |
      calleeName(c) = ["Path", "PurePath", "join", "str", "fspath", "abspath", "expanduser", "resolve", "with_suffix", "with_name", "realpath"] and
      (
        result = pathKeyExpr(c.getArg(count(c.getAnArg()) - 1), d + 1)
        or
        not exists(c.getAnArg()) and result = pathKeyExpr(c.getFunc().(Attribute).getObject(), d + 1)
      )
      or
      not calleeName(c) = ["Path", "PurePath", "join", "str", "fspath", "abspath", "expanduser", "resolve", "with_suffix", "with_name", "realpath"] and
      result = "call:" + calleeName(c)
    )
    or
    result = "attr:" + e.(Attribute).getName()
    or
    exists(Parameter p | e.(Name).getVariable() = p.getVariable() and result = "param:" + p.getName())
    or
    e instanceof Name and not exists(Parameter p | e.(Name).getVariable() = p.getVariable()) and
    result = "var:" + e.(Name).getId()
  )
}

string pathKey(DataFlow::Node p) {
  exists(DataFlow::Node s | s = p.getALocalSource() |
    result = pathKeyExpr(s.asExpr(), 0)
    or
    result = "param:" + s.(DataFlow::ParameterNode).getParameter().getName()
    or
    s.asExpr() instanceof Name and not s instanceof DataFlow::ParameterNode and
    not exists(pathKeyExpr(s.asExpr(), 0)) and result = "var:" + s.asExpr().(Name).getId()
  )
}

/* ======================================================================
 * 5. Primitive ghi
 * ==================================================================== */
predicate persistentField(Attribute field, Class cls) {
  field.getObject().(Name).getId() = "self" and field.getScope().getScope() = cls and
  exists(Return ret, Attribute exported |
    ret.getScope().getScope() = cls and exported = ret.getValue() and
    exported.getObject().(Name).getId() = "self" and exported.getName() = field.getName()) and
  exists(DataFlow::MethodCallNode mutate, Attribute target |
    target = mutate.getObject().asExpr() and target.getScope().getScope() = cls and
    target.getObject().(Name).getId() = "self" and target.getName() = field.getName() and
    mutate.getMethodName() = ["append", "extend", "insert", "update"])
}

string fieldKey(Attribute field, Class cls) {
  result = "unresolved:instance:" + cls.getLocation().getFile().getRelativePath() + ":" +
    cls.getLocation().getStartLine() + ":" + field.getName()
}

string sqlText(SqlExecution e) {
  result = literalIn(e.getSql().getALocalSource().asExpr())
  or
  result = literalIn(e.getSql().asExpr())
}

API::Node fromModule(string mod) {
  result = API::moduleImport(mod)
  or
  result = fromModule(mod).getAMember()
  or
  result = fromModule(mod).getReturn()
}

/** SDK handles may come from factories, never from query payloads or dictionaries. */
API::Node vectorHandle() {
  result = API::moduleImport(vectorModule())
  or result = vectorHandle().getAMember()
  or result = vectorHandle().getMember([
    "Client", "PersistentClient", "EphemeralClient", "HttpClient", "AsyncHttpClient",
    "QdrantClient", "AsyncQdrantClient", "Pinecone", "MilvusClient", "Collection",
    "connect", "connect_to_local", "connect_to_custom", "connect_to_weaviate_cloud",
    "get_or_create_collection", "create_collection", "get_collection", "Index",
    "open_table", "create_table"
  ]).getReturn()
}

string collectionName(DataFlow::CallCfgNode call) {
  exists(API::CallNode mk |
    mk = vectorHandle().getMember(["get_or_create_collection", "create_collection", "get_collection", "Index", "open_table"]).getACall() and
    call = mk.getReturn().getAMember().getACall() and
    result = mk.getParameter(0, "name").asSink().asExpr().(StringLiteral).getText()
  )
}

/** Hàm (hoặc các hàm nó gọi) có thực hiện đổi tên/thay thế file: dấu hiệu ghi đè nguyên tử */
predicate doesAtomicReplace(Function f) {
  exists(Call c | c.getScope() = f and calleeName(c).regexpMatch("(?i).*(replace|rename|move).*"))
  or
  exists(Function g | calls(f, g) and doesAtomicReplace(g))
}

/** Phạm vi để nâng: lambda/hàm lồng được quy về hàm định nghĩa nó (dữ liệu đi vào qua biến bắt giữ) */
Function liftScope(ControlFlowNode n) {
  exists(Scope s | s = n.getScope() |
    if s.(Function).isLambda() then result = s.getEnclosingScope() else result = s
  )
}

/**
 * primWrite(site, data, key, backend, mode):
 *   site = điểm ghi primitive; key = khoá kho ("?" nếu chưa biết)
 */
predicate primWrite(ControlFlowNode site, DataFlow::Node data, string key, string backend, string mode) {
  // Instance state exported by another method is a RAM-store candidate.
  exists(DataFlow::MethodCallNode w, Attribute field, Class cls |
    field = w.getObject().asExpr() and persistentField(field, cls) and
    w.getMethodName() = ["append", "extend", "insert", "update"] and
    site = w.asCfgNode() and data = w.getArg(_) and backend = "ram" and
    key = fieldKey(field, cls) and
    (if w.getMethodName() = "update" then mode = "replace" else mode = "append")
  )
  or
  // Serialization writes through the supplied file handle, not its return value.
  exists(API::CallNode dump, API::CallNode opened, string m |
    dump = API::moduleImport("json").getMember("dump").getACall() and
    opened = API::builtin("open").getACall() and
    dump.getParameter(1, "fp").asSink() = opened.getReturn().getAValueReachableFromSource() and
    data = dump.getParameter(0, "obj").asSink() and site = dump.asCfgNode() and
    m = opened.getParameter(1, "mode").asSink().asExpr().(StringLiteral).getText() and
    m.regexpMatch(".*[wax+].*") and backend = "file" and
    key = pathKey(opened.getParameter(0, "file").asSink()) and
    (if m.matches("%a%") then mode = "append" else mode = "replace")
  )
  or
  // file: open(path, mode).write(...)
  exists(API::CallNode openCall, DataFlow::CallCfgNode w, string m |
    openCall = API::builtin("open").getACall() and
    w = openCall.getReturn().getMember(["write", "writelines"]).getACall() and
    site = w.asCfgNode() and data = w.getArg(0) and
    (if exists(openCall.getParameter(0, "file").asSink()) then key = pathKey(openCall.getParameter(0, "file").asSink()) else key = "?") and
    (m = openCall.getParameter(1, "mode").asSink().asExpr().(StringLiteral).getText() or not exists(openCall.getParameter(1, "mode").asSink()) and m = "r") and
    m.regexpMatch(".*[wax+].*") and
    backend = "file" and
    (if m.matches("%a%") then mode = "append" else mode = "replace")
  )
  or
  // file: mô hình sẵn của CodeQL (Path.write_text, ...), trừ dạng open().write đã xử lý ở trên
  exists(FileSystemWriteAccess w |
    not exists(API::CallNode o | o = API::builtin("open").getACall() and w = o.getReturn().getMember(["write", "writelines"]).getACall()) and
    site = w.asCfgNode() and data = w.getADataNode() and
    (if exists(w.getAPathArgument()) then key = pathKey(w.getAPathArgument()) else key = "?") and
    backend = "file" and mode = "replace"
  )
  or
  // file: ghi qua handle là tham số của callback (mẫu ghi nguyên tử: write_fn(f) với f từ mkstemp/fdopen)
  exists(DataFlow::MethodCallNode w, DataFlow::ParameterNode h |
    w.getMethodName() = ["write", "writelines"] and
    w.getObject().getALocalSource() = h and
    h.getParameter().asName().getScope().(Function).isLambda() and
    site = w.asCfgNode() and data = w.getArg(0) and key = "?" and backend = "file" and
    (if doesAtomicReplace(liftScope(site)) then mode = "replace" else mode = "unknown")
  )
  or
  // SQL
  exists(SqlExecution e, string sql |
    sql = sqlText(e) and sql.regexpMatch("(?is)\\s*(insert|update|replace|upsert).*") and
    site = e.asCfgNode() and
    data = e.(DataFlow::CallCfgNode).getArg([1 .. 3]) and backend = "sql" and
    key = "table:" + sql.regexpCapture("(?is)\\s*(?:insert\\s+(?:or\\s+\\w+\\s+)?into|update|replace\\s+into)\\s+(\\w+).*", 1) and
    (if sql.regexpMatch("(?is)\\s*insert.*") and not sql.regexpMatch("(?is).*on\\s+conflict.*") then mode = "append" else mode = "replace")
  )
  or
  // vector DB
  exists(DataFlow::CallCfgNode w, string meth |
    meth = ["add", "upsert", "update", "add_texts", "add_documents", "insert"] and
    w = vectorHandle().getMember(meth).getACall() and
    site = w.asCfgNode() and backend = "vector" and
    // Prefer content-bearing argument; metadata-only rows would duplicate the content row.
    (data = w.getArgByName(["documents", "texts", "points", "vectors"]) or
     (not exists(w.getArgByName(["documents", "texts", "points", "vectors"])) and
      (data = w.getArgByName("embeddings") or data = w.getArg(0)))) and
    (key = "coll:" + collectionName(w) or not exists(collectionName(w)) and key = "?") and
    (if meth = ["upsert", "update"] then mode = "replace" else mode = "append")
  )
  or
  // RAM: biến toàn cục làm bộ nhớ
  exists(DataFlow::MethodCallNode w, Name base |
    w.getObject().asExpr() = base and base.getVariable() instanceof GlobalVariable and
    w.getMethodName() = ["append", "extend", "insert", "update", "setdefault"] and
    site = w.asCfgNode() and data = w.getArg(_) and backend = "ram" and key = "var:" + base.getId() and
    (if w.getMethodName() = ["append", "extend", "insert"] then mode = "append" else mode = "replace")
  )
}

/** Tên tham số dùng để nâng điểm ghi/đọc lên caller (đích còn là tham số) */
bindingset[key]
string liftParam(string key, Function f) {
  key.matches("param:%") and result = key.suffix(6) and exists(f.getArgByName(result))
  or
  key = "?" and
  exists(Parameter p | p = f.getAnArg() |
    (p.getName().regexpMatch(pathParamPattern()) or p.getAnnotation().getASubExpression*().(Name).getId() = ["Path", "PathLike"]) and
    result = p.getName()
  )
}

/** Tham số q của f mà dữ liệu `inner` suy ra từ đó (trực tiếp, qua biến bắt giữ, hoặc qua nguồn cục bộ) */
pragma[inline]
predicate dataFromParam(DataFlow::Node inner, Function f, Parameter q) {
  q = f.getAnArg() and not isReceiverParam(q) and
  (
    inner.asExpr().getASubExpression*().(Name).getVariable() = q.getVariable()
    or
    inner.getALocalSource().asExpr().getASubExpression*().(Name).getVariable() = q.getVariable()
  )
}

/** Điểm ghi sau khi nâng; depth = số lần nâng */
predicate writeAt(ControlFlowNode site, DataFlow::Node data, string key, string backend, string mode, int depth) {
  primWrite(site, data, key, backend, mode) and depth = 0
  or
  exists(ControlFlowNode inner, DataFlow::Node idata, string ikey, Function f, string pn, CallNode c, int d |
    writeAt(inner, idata, ikey, backend, mode, d) and
    d < 5 and depth = d + 1 and
    f = liftScope(inner) and pn = liftParam(ikey, f) and
    edge(c, f) and site = c and
    (
      exists(Parameter q | dataFromParam(idata, f, q) and data.asCfgNode() = argFor(c, f, q))
      or
      not dataFromParam(idata, f, _) and data = idata
    ) and
    key = pathKey(any(DataFlow::Node a | a.asCfgNode() = argFor(c, f, f.getArgByName(pn))))
  )
}

/** Điểm ghi cuối cùng: không nâng tiếp được nữa */
class MemWrite extends ControlFlowNode {
  MemWrite() {
    exists(string key, int d |
      writeAt(this, _, key, _, _, d) and
      not exists(Function f, string pn, CallNode c |
        f = liftScope(this) and pn = liftParam(key, f) and edge(c, f)
      )
    )
  }

  DataFlow::Node data() { writeAt(this, result, _, _, _, _) }

  string key() { writeAt(this, _, result, _, _, _) }

  string backend() { writeAt(this, _, _, result, _, _) }

  string baseMode() { writeAt(this, _, _, _, result, _) }

  string mode() {
    if literalIn(this.getNode()).regexpMatch("(?i).*\\bversion\\b.*") then result = "versioned" else result = this.baseMode()
  }
}

/* ======================================================================
 * 6. Primitive đọc (cùng cơ chế nâng)
 * ==================================================================== */
predicate primRead(ControlFlowNode site, string key, string backend, string strategy) {
  exists(Attribute field, Class cls, Return ret |
    persistentField(field, cls) and ret.getValue().getASubExpression*() = field and
    site.getNode() = field and key = fieldKey(field, cls) and backend = "ram" and strategy = "scan"
  )
  or
  // open(path) ở chế độ đọc
  exists(API::CallNode o, string m |
    o = API::builtin("open").getACall() and site = o.asCfgNode() and
    (m = o.getParameter(1, "mode").asSink().asExpr().(StringLiteral).getText() or not exists(o.getParameter(1, "mode").asSink()) and m = "r") and
    not m.regexpMatch(".*[wax].*") and
    (if exists(o.getParameter(0, "file").asSink()) then key = pathKey(o.getParameter(0, "file").asSink()) else key = "?") and
    backend = "file" and strategy = "scan"
  )
  or
  // json.load(f) / json.loads(s): treat as file read when fp arg resolves to an open() handle
  exists(API::CallNode jload, API::CallNode opened |
    jload = API::moduleImport("json").getMember("load").getACall() and
    opened = API::builtin("open").getACall() and
    jload.getParameter(0, "fp").asSink() = opened.getReturn().getAValueReachableFromSource() and
    site = jload.asCfgNode() and backend = "file" and strategy = "scan" and
    key = pathKey(opened.getParameter(0, "file").asSink())
  )
  or
  // Path.read_text / read_bytes
  exists(DataFlow::MethodCallNode r |
    r.getMethodName() = ["read_text", "read_bytes"] and site = r.asCfgNode() and
    key = pathKey(r.getObject()) and backend = "file" and strategy = "scan"
  )
  or
  // SQL SELECT (kể cả câu lệnh ghép bằng f-string)
  exists(SqlExecution e, string sql |
    sql = sqlText(e) and sql.regexpMatch("(?is)\\s*(select|with)\\b.*") and site = e.asCfgNode() and backend = "sql" and
    key = "table:" + sql.regexpCapture("(?is).*?\\bfrom\\s+(\\w+).*", 1) and
    (
      if sql.regexpMatch("(?is).*(<->|<=>|cosine|embedding|vector).*") then strategy = "semantic"
      else if sql.regexpMatch("(?is).*\\bmatch\\b.*|.*fts.*") then strategy = "lexical-fts"
      else strategy = "lexical"
    )
  )
  or
  exists(DataFlow::CallCfgNode r, string meth |
    meth = ["query", "get", "peek", "search", "similarity_search", "similarity_search_with_score", "max_marginal_relevance_search", "hybrid", "near_text"] and
    r = vectorHandle().getMember(meth).getACall() and site = r.asCfgNode() and backend = "vector" and
    (key = "coll:" + collectionName(r) or not exists(collectionName(r)) and key = "?") and
    (if meth = "peek" then strategy = "scan" else if meth = "get" then strategy = "lexical" else if meth = "hybrid" then strategy = "hybrid" else strategy = "semantic")
  )
}

/** Keep the source at the caller for a returned read, including split file contents. */
private predicate returnedRead(ControlFlowNode inner, Return ret) {
  ret.getValue() = inner.getNode()
  or
  exists(DataFlow::MethodCallNode split, DataFlow::MethodCallNode read |
    read.asCfgNode() = inner and read.getMethodName() = ["read_text", "read_bytes"] and
    split.getObject() = read and split.getMethodName() = ["split", "rsplit", "splitlines"] and
    ret.getValue() = split.asExpr()
  )
}

bindingset[innerKey]
private predicate liftRead(ControlFlowNode inner, string innerKey, CallNode caller, string outerKey) {
  exists(Return ret, Function f, string pn, DataFlow::Node arg |
    f = inner.getScope() and ret.getScope() = f and returnedRead(inner, ret) and
    pn = liftParam(innerKey, f) and edge(caller, f) and
    arg.asCfgNode() = argFor(caller, f, f.getArgByName(pn)) and outerKey = pathKey(arg)
  )
}

predicate readAt(ControlFlowNode site, string key, string backend, string strategy, int depth) {
  primRead(site, key, backend, strategy) and depth = 0
  or
  exists(ControlFlowNode inner, string ikey, int d |
    readAt(inner, ikey, backend, strategy, d) and d < 5 and depth = d + 1 and
    liftRead(inner, ikey, site, key)
  )
}

class MemRead extends ControlFlowNode {
  MemRead() {
    exists(string key, int depth |
      readAt(this, key, _, _, depth) and
      (depth = 5 or not liftRead(this, key, _, _))
    )
  }

  string key() { readAt(this, result, _, _, _) }

  string backend() { readAt(this, _, result, _, _) }

  string strategy() { readAt(this, _, _, result, _) }

  DataFlow::Node node() { result.asCfgNode() = this }
}

/* ======================================================================
 * 7. Xoá / quên (Ω)
 * ==================================================================== */
predicate deleteOp(ControlFlowNode site, string backend, string key, string how) {
  // pathlib glob results are paths even where the bundled type model loses iterator elements.
  exists(For loop, FileSystemAccess glob, Call iterator, DataFlow::MethodCallNode unlink |
    iterator = loop.getIter() and glob.asExpr() = iterator and
    calleeName(iterator) = ["glob", "rglob", "iterdir"] and
    unlink.getMethodName() = "unlink" and
    unlink.getObject().asExpr().(Name).getVariable() = loop.getTarget().(Name).getVariable() and
    site = unlink.asCfgNode() and backend = "file" and how = "physical" and
    key = "unresolved:glob:" + loc(glob.asCfgNode())
  )
  or
  // xoá vật lý
  exists(FileSystemAccess a, Call c |
    a.asCfgNode() = site and c = site.getNode() and calleeName(c) = ["remove", "unlink", "rmtree", "rmdir"] and
    backend = "file" and key = pathKey(a.getAPathArgument()) and how = "physical"
  )
  or
  // Path(...).unlink() — instance method on pathlib.Path, not caught by FileSystemAccess model
  exists(DataFlow::MethodCallNode unlinkCall |
    unlinkCall.getMethodName() = "unlink" and site = unlinkCall.asCfgNode() and
    not unlinkCall.getObject().asExpr().(Name).getVariable() instanceof GlobalVariable and
    backend = "file" and key = pathKey(unlinkCall.getObject()) and how = "physical"
  )
  or
  exists(SqlExecution e, string sql |
    sql = sqlText(e) and sql.regexpMatch("(?is)\\s*delete.*") and site = e.asCfgNode() and backend = "sql" and
    key = "table:" + sql.regexpCapture("(?is)\\s*delete\\s+from\\s+(\\w+).*", 1) and how = "physical"
  )
  or
  exists(DataFlow::CallCfgNode d |
    d = vectorHandle().getMember("delete").getACall() and site = d.asCfgNode() and
    backend = "vector" and (key = "coll:" + collectionName(d) or not exists(collectionName(d)) and key = "?") and how = "physical"
  )
  or
  exists(API::CallNode d |
    d = vectorHandle().getMember("delete_collection").getACall() and site = d.asCfgNode() and
    backend = "vector" and how = "physical" and
    (exists(DataFlow::Node nameArg |
       nameArg = d.getParameter(0, "name").asSink() |
       key = "coll:" + nameArg.getALocalSource().asExpr().(StringLiteral).getText()
     ) or not exists(DataFlow::Node nameArg |
       nameArg = d.getParameter(0, "name").asSink() and
       exists(nameArg.getALocalSource().asExpr().(StringLiteral))
     ) and key = "?")
  )
  or
  // xoá logic: hàm mang động từ xoá dẫn tới một lệnh ghi lại cùng kho
  exists(Function f, MemWrite w |
    f.getName().regexpMatch(deleteVerbPattern()) and site = f.getEntryNode() and
    w.getScope() = deleteReach(f, _) and
    backend = w.backend() and key = w.key() and how = "logical"
  )
}

/** Hàm khả đạt từ một hàm mang động từ xoá, tối đa 3 bước */
Function deleteReach(Function f, int d) {
  f.getName().regexpMatch(deleteVerbPattern()) and d = 0 and result = f
  or
  exists(Function g | g = deleteReach(f, d - 1) and d <= 3 and calls(g, result))
}

/** Hàm được tham chiếu như một giá trị (callback, đăng ký, dispatch table) */
predicate addressTaken(Function f) {
  exists(Name n | n.getId() = f.getName() and not exists(Call c | c.getFunc() = n) and n.getScope() != f and
    not exists(FunctionDef d | d.getDefinedFunction() = f and d.getATarget() = n))
  or
  exists(Attribute a | a.getName() = f.getName() and not exists(Call c | c.getFunc() = a) and f.isMethod())
}

predicate isRootFunction(Function e) { isEntryFunction(e) or isToolFunction(e) or addressTaken(e) }

predicate rootReach(Function g) { isRootFunction(g) or exists(Function f | rootReach(f) and calls(f, g)) }

predicate reachableFromEntry(ControlFlowNode n) { rootReach(n.getScope()) }

/* ======================================================================
 * 8. Điểm nén (K)
 * ==================================================================== */
/** Hàm khả đạt từ call k trong tối đa d bước (giới hạn để không lan ra hạ tầng chung) */
Function reachD(CallNode k, int d) {
  d = 0 and edge(k, result)
  or
  exists(Function f | f = reachD(k, d - 1) and d <= 5 and calls(f, result))
}

predicate compressCandidate(CallNode c) {
  calleeName(c.getNode()).regexpMatch(compressNamePattern()) and
  not exists(API::CallNode b | b = fromModule(binaryCompressModule()).getACall() and b.asCfgNode() = c) and
  exists(Function f | edge(c, f)) and
  // ngữ nghĩa: lời gọi thực sự dẫn tới một lời gọi LLM (tóm tắt bằng model)
  reachesLlm(c)
}

class CompressSite extends CallNode {
  CompressSite() { compressCandidate(this) }

  DataFlow::Node input() { result.asCfgNode() = this.getAnArg() }

  /** Lồng: call này nằm trong hàm mà một điểm nén khác gọi tới trực tiếp (bên trong hệ thống nén) */
  predicate isNested() { exists(CallNode o | compressCandidate(o) and o != this and edge(o, this.getScope())) }

  string nestedFlag() { if this.isNested() then result = "1" else result = "0" }
}

Expr conditionOf(ConditionBlock cb) { result = cb.getLastNode().getNode() }

/** Giá trị tĩnh của một toán hạng: số nguyên, hoặc hằng toàn cục được gán số nguyên */
string staticInt(Expr o) {
  result = o.(IntegerLiteral).getN()
  or
  exists(AssignStmt a |
    o.(Name).getVariable() instanceof GlobalVariable and
    a.getATarget().(Name).getVariable() = o.(Name).getVariable() and
    result = a.getValue().(IntegerLiteral).getN()
  )
}

/** Phân loại guard ngưỡng: giá trị tĩnh nếu có; "dynamic" nếu là ngưỡng tính lúc chạy; "time" nếu theo thời gian */
string guardExprKind(Expr condition) {
  exists(Expr c | c = condition |
    exists(Compare k | k = c.getASubExpression*() |
      exists(Expr o | o = k.getASubExpression*() | o.(Name).getId().regexpMatch(thresholdNamePattern()) or o.(Attribute).getName().regexpMatch(thresholdNamePattern()) or calleeName(o) = "len") and result = staticInt(k.getASubExpression())
      or
      not exists(staticInt(k.getASubExpression())) and
      exists(Expr o | o = k.getASubExpression() |
        o.(Name).getId().regexpMatch(thresholdNamePattern()) or o.(Attribute).getName().regexpMatch(thresholdNamePattern())
      ) and result = "dynamic"
      or
      exists(Expr o | o = k.getASubExpression() |
        o.(Name).getId().regexpMatch(timeNamePattern()) or o.(Attribute).getName().regexpMatch(timeNamePattern())
      ) and result = "time"
    )
    or
    calleeName(c.getASubExpression*()).regexpMatch("(?i).*(should_(compress|compact|summar)|exceeds|over_threshold|needs_compact).*") and
    result = "dynamic"
  )
}

string guardKind(ConditionBlock cb) { result = guardExprKind(conditionOf(cb)) }

predicate isThresholdGuard(ConditionBlock cb) { exists(guardKind(cb)) }

/* ======================================================================
 * 9. α, ι
 * ==================================================================== */
predicate isAuthName(Expr e) {
  e.(Name).getId().regexpMatch(authPattern()) or e.(Attribute).getName().regexpMatch(authPattern())
}

predicate locallyProtected(ControlFlowNode n) {
  exists(CallNode a | a.getScope() = n.getScope() and isAuthName(a.getNode().getFunc()) and a.strictlyDominates(n))
  or
  exists(Function f | f = n.getScope() |
    isAuthName(f.getADecorator().getASubExpression*()) or
    isAuthName(f.getDefinition().getArgs().getADefault().getASubExpression*())
  )
}

/* ---- Quan hệ "tổ tiên" có điểm xuất phát: chỉ tính cho các hàm chứa W, R, K ---- */
predicate targetFn(Function t) {
  exists(MemWrite w | w.getScope() = t) or
  exists(MemRead r | r.getScope() = t) or
  exists(CompressSite k | k.getScope() = t)
}

/** f gọi (bắc cầu) tới hàm mục tiêu t */
predicate ancestorOf(Function f, Function t) {
  targetFn(t) and calls(f, t)
  or
  exists(Function g | calls(f, g) and ancestorOf(g, t))
}

/** site là điểm thực thi của n: chính n, hoặc call site dẫn (bắc cầu) tới hàm chứa n (n thuộc hàm mục tiêu) */
predicate executesVia(ControlFlowNode n, ControlFlowNode site) {
  site = n
  or
  exists(Function f | edge(site, f) | f = n.getScope() or ancestorOf(f, n.getScope()))
}

/** Call site nằm trên đường gọi tới một hàm mục tiêu */
predicate onTargetPath(CallNode c) { exists(Function f | edge(c, f) and (targetFn(f) or ancestorOf(f, _))) }

predicate unprotected(ControlFlowNode n) {
  (n instanceof MemWrite or onTargetPath(n)) and
  not locallyProtected(n) and
  (
    not exists(CallNode c | edge(c, n.getScope()))
    or
    exists(CallNode c | edge(c, n.getScope()) and unprotected(c))
  )
}

predicate loopReach(Function g) {
  exists(AgentLoop l, CallNode c | l.contains(c.getNode()) and edge(c, g))
  or
  exists(Function f | loopReach(f) and calls(f, g))
}

predicate isContinuous(ControlFlowNode n) {
  exists(AgentLoop l | l.contains(n.getNode())) or loopReach(n.getScope())
}

predicate initReach(Function g) {
  g.getName().regexpMatch(initNamePattern()) or exists(Function f | initReach(f) and calls(f, g))
}

predicate isSessionStart(ControlFlowNode n) {
  initReach(n.getScope())
  or
  exists(Function e, ControlFlowNode site, AgentLoop loop, CallNode llmInLoop |
    isEntryFunction(e) and site.getScope() = e and executesVia(n, site) and
    not exists(AgentLoop l2 | l2.contains(site.getNode())) and
    loop.getScope() = e and loop.contains(llmInLoop.getNode()) and reachesLlm(llmInLoop) and
    site.getBasicBlock().dominates(llmInLoop.getBasicBlock())
  )
}

predicate rebuildReach(Function g) {
  g.getName().regexpMatch(rebuildNamePattern()) or exists(Function f | rebuildReach(f) and calls(f, g))
}

predicate isRebuild(ControlFlowNode n) { rebuildReach(n.getScope()) }

/* ======================================================================
 * 10. Sources
 * ==================================================================== */
predicate isSourceOfKind(DataFlow::Node n, string kind) {
  n instanceof RemoteFlowSource and kind = "user"
  or
  n = any(Http::Client::Request r) and kind = "tool"
  or
  exists(Return r, Function f | isToolFunction(f) and r.getScope() = f and n.asExpr() = r.getValue() and kind = "tool")
  or
  exists(Function f | isToolFunction(f) and n.(DataFlow::ParameterNode).getParameter() = f.getAnArg()) and
  kind = "toolarg"
  or
  n = any(LlmApiCall l) and kind = "llm"
  or
  n = any(MemRead r).node() and kind = "memory"
}

/** Bước taint bổ sung: hẹp, chỉ cho các API phổ biến, để chạy được trên repo lớn */
predicate agentTaintStep(DataFlow::Node a, DataFlow::Node b) {
  exists(LlmApiCall l | b = l and a = llmInput(l))
  or
  exists(DataFlow::MethodCallNode m | b = m and a = m.getObject() |
    // "get" on a dict result of an SDK call is propagated below; exclude generic dict.get
    // to prevent query payloads from masquerading as vector store handles.
    m.getMethodName() = ["fetchall", "fetchone", "fetchmany", "json", "read", "readline", "readlines", "model_dump", "to_dict", "decode", "items", "values"]
  )
  or
  exists(DataFlow::AttrRead r | b = r and a = r.getObject() |
    r.getAttributeName() = ["content", "text", "choices", "message", "output", "output_text", "data", "documents", "results", "arguments", "tool_calls"]
  )
  or
  // "get" on a vector query result only: avoids false-positives from plain dict.get calls
  exists(DataFlow::MethodCallNode m |
    b = m and a = m.getObject() and m.getMethodName() = "get" |
    exists(DataFlow::CallCfgNode qcall |
      qcall = vectorHandle().getMember(["query", "search", "similarity_search"]).getACall() and
      a.getALocalSource().asCfgNode() = qcall.asCfgNode()
    )
  )
  or
  exists(API::CallNode c | c = API::builtin("dict").getMember("fromkeys").getACall() and b = c and a = c.getParameter(0, "iterable").asSink())
  or
  fallbackFlowStep(a, b)
  or
  tupleArgumentStep(a, b)
  or
  classFieldStep(a, b)
  or
  exists(Starred unpack, Expr container |
    (unpack = container.(List).getAnElt() or unpack = container.(Tuple).getAnElt()) and
    a.asExpr() = unpack.getValue() and b.asExpr() = container)
}

/**
 * Trạng thái đối tượng: giá trị ghi vào self.X (hoặc self.X[k]) trong một method
 * chảy tới chỗ đọc self.X trong method khác của cùng lớp. Không phân biệt instance (xấp xỉ trên).
 */
predicate classFieldStep(DataFlow::Node a, DataFlow::Node b) {
  exists(Class cls, string attr, AssignStmt st, Attribute t, Attribute r |
    st.getScope().getScope() = cls and
    (t = st.getATarget() or t = st.getATarget().(Subscript).getObject()) and
    t.getName() = attr and t.getObject().(Name).getId() = "self" and
    a.asExpr() = st.getValue() and
    r.getScope().getScope() = cls and r.getName() = attr and r.getObject().(Name).getId() = "self" and
    r != t and b.asExpr() = r
  )
}

predicate isFilterOutput(DataFlow::Node n) {
  exists(DataFlow::CallCfgNode c | c = n and calleeName(c.asExpr()).regexpMatch(filterPattern()))
}

string loc(ControlFlowNode n) {
  result = n.getLocation().getFile().getRelativePath() + ":" + n.getLocation().getStartLine()
}

/** Path reports exclude edges supported only by name coincidence. */
predicate pathEdge(CallNode c, Function f) {
  exists(string kind | kind = edgeKind(c, f) and kind != "unique-name")
}
predicate pathCalls(Function caller, Function callee) {
  exists(CallNode c | c.getScope() = caller and pathEdge(c, callee))
}
predicate pathAncestor(Function f, Function target) {
  targetFn(target) and pathCalls(f, target)
  or exists(Function mid | pathCalls(f, mid) and pathAncestor(mid, target))
}
string selector(CallNode c) {
  exists(If branch, Compare comparison, StringLiteral value |
    branch.getScope() = c.getScope() and branch.getAStmt().contains(c.getNode()) and
    comparison = branch.getTest().getASubExpression*() and
    value = comparison.getASubExpression*() |
    result = comparison.toString() + ":" + value.getText())
}
