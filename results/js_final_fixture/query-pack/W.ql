/** @name JavaScript memory writes @id agent-memory-js/w */
import AgentCore
import Flows
from Write w, string sources, string tainted
where
  (if exists(writeSource(w)) then sources = concat(writeSource(w), "+") else sources = "unknown") and
  (if writeSource(w) = "memory" then tainted = "1" else tainted = "unknown")
select location(w) as l, owner(w) as fn, "unknown" as k_i, sources,
  tainted as tau_i, "unknown" as phi_i, "unmodeled" as phi_why,
  w.backend() as beta, w.mode() as sigma, "unknown" as alpha_i, w.key() as store
