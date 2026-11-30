/** @name Compression with taint @id agent-memory/k */
import python
import AgentCore
import Flows
import Compression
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

from CompressSite k, string th, string m
where
  (if exists(theta(k)) then th = concat(theta(k), "|") else th = "unknown") and
  (if exists(mu(k)) then m = concat(mu(k), "+") else m = "unknown")
select loc(k) as l, k.getScope().getName() as fn, calleeName(k.getNode()) as callee, labels(k) as labels,
  k.nestedFlag() as nested,
  th as theta_j, m as mu_j, nu(k) as nu_j,
  concat(guardEvidence(k), "|") as guard_evidence
