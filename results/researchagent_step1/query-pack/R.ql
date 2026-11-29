/** @name Φ_R @id agent-memory/r */
import python
import AgentCore
import Flows

/** Only read-to-LLM flow is needed here; do not compute write/guard/compression sinks. */
module ReadConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) { exists(MemRead r | n = r.node()) }
  predicate isSink(DataFlow::Node n) { exists(LlmApiCall l | n = llmInput(l)) }
  predicate isAdditionalFlowStep(DataFlow::Node a, DataFlow::Node b) { agentTaintStep(a, b) }
}
module FilteredReadConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) { ReadConfig::isSource(n) }
  predicate isSink(DataFlow::Node n) { ReadConfig::isSink(n) }
  predicate isAdditionalFlowStep(DataFlow::Node a, DataFlow::Node b) { agentTaintStep(a, b) }
  predicate isBarrier(DataFlow::Node n) { isFilterOutput(n) }
}
module ReadFlow = TaintTracking::Global<ReadConfig>;
module FilteredReadFlow = TaintTracking::Global<FilteredReadConfig>;

string iota(MemRead r) {
  isSessionStart(r) and result = "session-start"
  or
  viaTool(r) and result = "on-demand"
  or
  isContinuous(r) and result = "continuous"
  or
  isRebuild(r) and result = "rebuild"
}

predicate toLlm(MemRead r, boolean filtered) {
  exists(LlmApiCall l, DataFlow::Node a | a = llmInput(l) |
    filtered = false and ReadFlow::flow(r.node(), a)
    or
    filtered = true and FilteredReadFlow::flow(r.node(), a)
  )
}

from MemRead r, string io, int toL, int d
where
  (if exists(iota(r)) then io = concat(iota(r), "+") else io = "other") and
  (if toLlm(r, false) then toL = 1 else toL = 0) and
  (if toLlm(r, true) then d = 1 else d = 0)
select loc(r) as l, r.getScope().getName() as fn, io as iota_k, r.strategy() as rho_k, d as delta_k, toL as to_llm,
  r.backend() as beta, r.key() as store
