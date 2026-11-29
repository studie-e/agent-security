/** Flows.qll — hai cấu hình taint, φ, kênh C1–C4. */

import python
import AgentCore

/** Guard có chi phối (liên thủ tục) một lệnh ghi bộ nhớ: chỉ những guard này mới cần hỏi taint */
predicate guardsAWrite(ConditionBlock cb) {
  exists(MemWrite w, ControlFlowNode site | executesVia(w, site) and cb.controls(site.getBasicBlock(), _))
}

predicate interestingSink(DataFlow::Node n) {
  n = any(MemWrite w).data()
  or
  n = any(CompressSite k).input()
  or
  exists(CompressSite k, Function f, CallNode c | edge(k, f) and c.getScope() = f and reachesLlm(c) and n.asCfgNode() = c.getAnArg())
  or
  exists(LlmApiCall l | n = llmInput(l))
  or
  exists(ConditionBlock cb | guardsAWrite(cb) and n.asExpr() = conditionOf(cb).getASubExpression*())
}

module AgentConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) { isSourceOfKind(n, _) }

  predicate isSink(DataFlow::Node n) { interestingSink(n) }

  predicate isAdditionalFlowStep(DataFlow::Node a, DataFlow::Node b) { agentTaintStep(a, b) }
}

module AgentFlow = TaintTracking::Global<AgentConfig>;

module FilteredConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) { isSourceOfKind(n, _) }

  predicate isSink(DataFlow::Node n) { interestingSink(n) }

  predicate isAdditionalFlowStep(DataFlow::Node a, DataFlow::Node b) { agentTaintStep(a, b) }

  predicate isBarrier(DataFlow::Node n) { isFilterOutput(n) }
}

module FilteredFlow = TaintTracking::Global<FilteredConfig>;

string untrusted() { result = ["user", "tool", "toolarg", "memory"] }

string kindsReaching(DataFlow::Node sink) {
  result = concat(string k | exists(DataFlow::Node s | isSourceOfKind(s, k) and AgentFlow::flow(s, sink)) | k, "+")
}

/** φ = LLM: bị guard phụ thuộc output LLM chi phối, hoặc chạy trong một tool (tool call do model phát) */
predicate llmGated(ControlFlowNode n, string why) {
  exists(ConditionBlock cb, ControlFlowNode site, DataFlow::Node src, DataFlow::Node g |
    executesVia(n, site) and cb.controls(site.getBasicBlock(), _) and not isThresholdGuard(cb) and
    isSourceOfKind(src, "llm") and AgentFlow::flow(src, g) and
    g.asExpr() = conditionOf(cb).getASubExpression*() and
    why = "guard@" + loc(cb.getLastNode())
  )
  or
  viaTool(n) and why = "tool-call"
}

/* ---------------- Kênh C1–C4 (định nghĩa theo cơ chế kích hoạt) ---------------- */
predicate isMemoryTool(Function f) {
  isToolFunction(f) and
  (
    f.getName().regexpMatch(memToolPattern())
    or
    // tool đăng ký bằng lời gọi register(name="memory", handler=...)
    exists(Call reg |
      kwArg(reg, ["handler", "func", "function", "fn", "callback", "implementation"]).(Lambda).getInnerScope() = f and
      kwArg(reg, "name").(StringLiteral).getText().regexpMatch(memToolPattern())
    )
  )
}

predicate memToolReach(Function g) { isMemoryTool(g) or exists(Function f | memToolReach(f) and calls(f, g)) }

predicate viaMemoryTool(ControlFlowNode n) { memToolReach(n.getScope()) }

predicate explicitCommandGated(ControlFlowNode n) {
  exists(ConditionBlock cb, ControlFlowNode site |
    executesVia(n, site) and cb.controls(site.getBasicBlock(), _) and
    literalIn(conditionOf(cb)).regexpMatch(explicitCmdPattern())
  )
}

predicate endpointReach(Function g) {
  isEntryFunction(g) and not exists(AgentLoop l | l.getScope() = g)
  or
  exists(Function f | endpointReach(f) and calls(f, g))
}

predicate dedicatedWriteEndpoint(ControlFlowNode n) { endpointReach(n.getScope()) }

/** Agent có chính sách lưu giữ: có literal mô tả chính sách ở bất kỳ đâu trong mã */
predicate hasRetentionPolicy() { exists(StringLiteral s | s.getText().regexpMatch(retentionPolicyPattern())) }

/** Guard lấy giá trị từ một lời gọi LLM có prompt chứa chính sách lưu giữ */
predicate llmGatedByPolicy(ControlFlowNode n) {
  exists(ConditionBlock cb, ControlFlowNode site, CallNode pc, DataFlow::Node g |
    executesVia(n, site) and cb.controls(site.getBasicBlock(), _) and not isThresholdGuard(cb) and
    reachesLlm(pc) and literalIn(pc.getNode()).regexpMatch(retentionPolicyPattern()) and
    DataFlow::localFlow(any(DataFlow::Node s | s.asCfgNode() = pc), g) and
    g.asExpr() = conditionOf(cb).getASubExpression*()
  )
}

string channel(MemWrite w) {
  (
    viaMemoryTool(w) or
    explicitCommandGated(w) or
    dedicatedWriteEndpoint(w) and exists(DataFlow::Node s | isSourceOfKind(s, "user") and AgentFlow::flow(s, w.data()))
  ) and
  result = "C1"
  or
  (llmGatedByPolicy(w) or viaMemoryTool(w) and hasRetentionPolicy()) and result = "C2"
  or
  exists(CompressSite k, Function f | edge(k, f) and (f = w.getScope() or ancestorOf(f, w.getScope()))) and result = "C3"
  or
  (w.key().regexpMatch(skillPattern()) or w.getScope().(Function).getName().regexpMatch(skillPattern())) and
  result = "C4"
}
