/** @name Candidate cached reads with physical origin @id agent-memory/snapshot-reads */
import python
import AgentCore

module SnapshotConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) { exists(MemRead r | n = r.node() and r.backend() != "ram") }
  predicate isSink(DataFlow::Node n) {
    exists(AssignStmt st, Attribute target |
      (target = st.getATarget() or target = st.getATarget().(Subscript).getObject()) and
      target.getObject().(Name).getId() = "self" and n.asExpr() = st.getValue())
  }
  predicate isAdditionalFlowStep(DataFlow::Node a, DataFlow::Node b) { agentTaintStep(a,b) }
}
module SnapshotFlow = TaintTracking::Global<SnapshotConfig>;

/* Require data dependence into the assignment, not merely co-location. */
from MemRead origin, AssignStmt st, Attribute target, Attribute read, Class cls
where
  origin.getScope() = st.getScope() and st.getScope().getScope() = cls and
  (target = st.getATarget() or target = st.getATarget().(Subscript).getObject()) and
  target.getObject().(Name).getId() = "self" and
  read.getScope().getScope() = cls and read.getScope() != st.getScope() and
  read.getName() = target.getName() and read.getObject().(Name).getId() = "self" and
  exists(DataFlow::AttrRead access | access.asExpr() = read) and
  SnapshotFlow::flow(origin.node(), DataFlow::exprNode(st.getValue()))
select read.getLocation().getFile().getRelativePath() as file,
  read.getLocation().getStartLine() as line, read.getScope().getName() as fn,
  origin.backend() as origin_backend, origin.key() as store, loc(origin) as origin_at,
  target.getName() as field, "taint-to-field;instance-insensitive" as evidence
