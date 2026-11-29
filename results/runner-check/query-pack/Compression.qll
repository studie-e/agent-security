import python
import AgentCore
/** Các hàm thực thi khi gọi điểm nén */
Function reached(CompressSite k) { result = reachD(k, _) }

/** Lời gọi bên trong hàm được gọi trực tiếp, thực hiện phần việc chính (gọi LLM, ghi kho, hoặc hàm summary) */
CallNode coreCall(CompressSite k) {
  exists(Function f | edge(k, f) and result.getScope() = f |
    reachesLlm(result) or result instanceof MemWrite or
    exists(Function g | edge(result, g) and g.getName().regexpMatch("(?i).*summar.*"))
  )
}

string guardEvidence(CompressSite k) {
  exists(If branch | branch.getScope() = k.getScope() and
    branch.getAStmt().contains(k.getNode()) and result = guardExprKind(branch.getTest()))
  or
  exists(ConditionBlock cb, ControlFlowNode site |
    (site = k or exists(Function f | edge(site, f) and (f = k.getScope() or calls(f, k.getScope())))) and cb.controls(site.getBasicBlock(), _) and result = guardKind(cb)
  )
  or
  // guard nằm trong hàm nén, chi phối phần việc chính
  exists(ConditionBlock cb | cb.controls(coreCall(k).getBasicBlock(), _) and result = guardKind(cb))
  or
  exists(ExceptStmt e | e.contains(k.getNode())) and result = "event"
  or
  kwArg(k.getNode(), "force").(True).toString() = "True" and result = "manual"
}

string mu(CompressSite k) {
  (reached(k).getName().regexpMatch("(?i).*summar.*") or
   exists(CallNode c | c.getScope() = reached(k) and reachesLlm(c) and literalIn(c.getNode()).regexpMatch("(?is).*(summar|condens).*")))
  and result = "summary"
  or
  exists(MemWrite w | w.getScope() = reached(k) and w.backend() = ["vector", "graph"]) and result = "graph"
  or
  reached(k).getName().regexpMatch("(?i).*(fallback|truncat|trim|rule_based|drop).*") and result = "rule"
  or
  reached(k).getName().regexpMatch("(?i).*(distill|extract_fact|facts).*") and result = "distill"
  or
  reached(k).getName().regexpMatch("(?i).*(fine_?tun|train).*") and result = "param"
  or
  reachesLlm(k) and result = "llm"
}

string labels(CompressSite k) {
  result = concat(Keyword kw | kw = k.getNode().getAKeyword() and kw.getValue() instanceof StringLiteral |
      kw.getArg() + "=" + kw.getValue().(StringLiteral).getText(), ",")
}


/** Explicit caller metadata is preserved verbatim, never interpreted by project name. */
string trigger(CompressSite k) {
  exists(Keyword kw | kw = k.getNode().getAKeyword() and
    kw.getArg() = ["trigger", "reason", "event"] |
    result = kw.getValue().(StringLiteral).getText())
}

string theta(CompressSite k) {
  if kwArg(k.getNode(), "force") instanceof True then result = "manual"
  else if exists(trigger(k)) then result = "trigger:" + trigger(k)
  else result = guardEvidence(k)
}