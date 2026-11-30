/** @name Flow within classes that load persistent data @id agent-memory/snapshot-flow */
import python
import AgentCore

external predicate selectedSource(string location);

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) {
    exists(MemRead r, Class cls | n = r.node() and selectedSource(loc(r)) and r.getScope().getScope() = cls)
  }
  predicate isSink(DataFlow::Node n) {
    exists(MemRead r, Class cls |
      selectedSource(loc(r)) and r.getScope().getScope() = cls and n.asExpr().getScope().getScope() = cls)
    or exists(Return ret | n.asExpr() = ret.getValue())
  }
  predicate isAdditionalFlowStep(DataFlow::Node a, DataFlow::Node b) { agentTaintStep(a, b) }
}
module Flow = TaintTracking::Global<Config>;

from MemRead r, DataFlow::Node n, Class cls
where r.getScope().getScope() = cls and
  Flow::flow(r.node(), n)
select loc(r) as source, n.getLocation().getFile().getRelativePath() as file, n.getLocation().getStartLine() as line,
  n.asExpr().getScope().getName() as fn, n.toString() as node
