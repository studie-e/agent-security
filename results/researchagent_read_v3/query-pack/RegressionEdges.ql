/** @name Regression fixture edges @id agent-memory/regression-edges */
import python
import AgentCore

from CallNode c, Function f
where c.getScope().getName() = "ambiguous" and edge(c, f)
select f.getScope().toString() as owner, f.getName() as target, edgeKind(c, f) as via
