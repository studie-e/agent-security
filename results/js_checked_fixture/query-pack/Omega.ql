/** @name JavaScript physical deletion candidates @id agent-memory-js/omega */
import AgentCore
from Delete d
select location(d) as l, owner(d) as fn, d.backend() as beta, d.key() as store,
  "physical" as how_deleted, "unknown" as reachable
