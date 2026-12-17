/** @name Regression fixture edges @id agent-memory/regression-edges */
import python
import AgentCore

from CallNode c, Function f
where edge(c, f)
select c.getScope().getName() as caller, f.getScope().toString() as owner,
  f.getName() as target, edgeKind(c, f) as via
