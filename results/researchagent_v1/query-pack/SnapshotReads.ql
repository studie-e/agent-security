/** @name Candidate cached reads with physical origin @id agent-memory/snapshot-reads */
import python
import AgentCore

/* Co-location is a candidate, not proof of data dependence. Keep origin backend. */
from MemRead origin, AssignStmt st, Attribute target, Attribute read, Class cls
where
  origin.getScope() = st.getScope() and st.getScope().getScope() = cls and
  (target = st.getATarget() or target = st.getATarget().(Subscript).getObject()) and
  target.getObject().(Name).getId() = "self" and
  read.getScope().getScope() = cls and read.getScope() != st.getScope() and
  read.getName() = target.getName() and read.getObject().(Name).getId() = "self" and
  exists(DataFlow::AttrRead access | access.asExpr() = read)
select read.getLocation().getFile().getRelativePath() as file,
  read.getLocation().getStartLine() as line, read.getScope().getName() as fn,
  origin.backend() as origin_backend, origin.key() as store, loc(origin) as origin_at,
  target.getName() as field, "structural-candidate" as evidence
