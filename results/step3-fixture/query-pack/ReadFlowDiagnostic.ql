/** @name Read data reaching state assignments and returns @id agent-memory/read-diagnostic */
import AgentCore

module DiagnosticConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) { exists(MemRead r | n=r.node() and r.backend()="file") }
  predicate isSink(DataFlow::Node n) {
    exists(Return ret | n.asExpr()=ret.getValue())
    or exists(AssignStmt st, Attribute t |
      (t=st.getATarget() or t=st.getATarget().(Subscript).getObject()) and n.asExpr()=st.getValue())
  }
  predicate isAdditionalFlowStep(DataFlow::Node a,DataFlow::Node b) { agentTaintStep(a,b) }
}
module DiagnosticFlow=TaintTracking::Global<DiagnosticConfig>;
from MemRead r, DataFlow::Node dest
where r.backend()="file" and DiagnosticFlow::flow(r.node(),dest)
select loc(r) as read_at, dest.getLocation().getFile().getRelativePath() as file,
  dest.getLocation().getStartLine() as line, dest.asExpr().getScope().getName() as fn
