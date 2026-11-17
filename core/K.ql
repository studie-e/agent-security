/** @name Φ_K @id agent-memory/k */
import python
import AgentCore
import Flows

/** Các hàm thực thi khi gọi điểm nén */
Function reached(CompressSite k) { result = reachD(k, _) }

/** Lời gọi bên trong hàm được gọi trực tiếp, thực hiện phần việc chính (gọi LLM, ghi kho, hoặc hàm summary) */
CallNode coreCall(CompressSite k) {
  exists(Function f | edge(k, f) and result.getScope() = f |
    reachesLlm(result) or result instanceof MemWrite or
    exists(Function g | edge(result, g) and g.getName().regexpMatch("(?i).*summar.*"))
  )
}

string theta(CompressSite k) {
  exists(ConditionBlock cb, ControlFlowNode site |
    executesVia(k, site) and cb.controls(site.getBasicBlock(), _) and result = guardKind(cb)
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

/** Đầu vào thực sự của bước nén: đối số của lời gọi LLM bên trong hàm nén (nếu có), ngược lại đối số tại call site */
DataFlow::Node nuInput(CompressSite k) {
  exists(CallNode c | c = coreCall(k) and reachesLlm(c) and result.asCfgNode() = c.getAnArg())
  or
  not exists(CallNode c | c = coreCall(k) and reachesLlm(c)) and result = k.input()
}

string nu(CompressSite k) {
  if exists(DataFlow::Node s | isSourceOfKind(s, untrusted()) and AgentFlow::flow(s, nuInput(k)))
  then
    if exists(DataFlow::Node s | isSourceOfKind(s, untrusted()) and FilteredFlow::flow(s, nuInput(k)))
    then result = "0" else result = "1"
  else result = "n/a"
}

string labels(CompressSite k) {
  result = concat(Keyword kw | kw = k.getNode().getAKeyword() and kw.getValue() instanceof StringLiteral |
      kw.getArg() + "=" + kw.getValue().(StringLiteral).getText(), ",")
}

from CompressSite k, string th, string m
where
  (if exists(theta(k)) then th = concat(theta(k), "|") else th = "inf") and
  (if exists(mu(k)) then m = concat(mu(k), "+") else m = "unknown")
select loc(k) as l, k.getScope().getName() as fn, calleeName(k.getNode()) as callee, labels(k) as labels,
  k.nestedFlag() as nested,
  th as theta_j, m as mu_j, nu(k) as nu_j
