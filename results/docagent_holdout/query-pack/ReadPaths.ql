/** @name Read paths by root and operation @id agent-memory/readpaths */
import ReadContexts

from MemRead r, Function e, ControlFlowNode site, Function op
where readPath(r, e, site, op)
select loc(r) as read_at, r.backend() as beta, r.key() as store,
  e.getName() as root, loc(site) as root_call, op.getName() as operation,
  context(e, site, op) as iota_k, r.strategy() as rho_k,
  concat(edgeKind(site, op), "+") as via
