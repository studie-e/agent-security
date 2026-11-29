/** @name JavaScript memory writes @id agent-memory-js/w
 *
 * Structural write report only. Source/taint classification is in StoreFlow.ql.
 * Removing taint computation here prevents combinatorial explosion on large codebases.
 */
import AgentCore

from Write w
select location(w) as l, owner(w) as fn, "unknown" as k_i, "unknown" as sources,
  "unknown" as tau_i, "unknown" as phi_i, "unmodeled" as phi_why,
  w.backend() as beta, w.mode() as sigma, "unknown" as alpha_i, w.key() as store
