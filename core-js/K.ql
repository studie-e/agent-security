/** @name JavaScript compression calls @id agent-memory-js/k */
import AgentCore
from Compress c
select location(c) as l, owner(c) as fn, c.getCalleeName() as callee,
  "unknown" as nested, c.theta() as theta_j, "llm" as mu_j, "unknown" as nu_j
