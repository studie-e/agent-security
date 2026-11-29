/** @name Structural writes without provenance taint @id agent-memory-js/wstruct */
import AgentCore
from Write w
select location(w) as l, owner(w) as fn, "unknown" as k_i, "unknown" as sources,
  "unknown" as tau_i, "unknown" as phi_i, "unmodeled" as phi_why,
  w.backend() as beta, w.mode() as sigma, "unknown" as alpha_i, w.key() as store
