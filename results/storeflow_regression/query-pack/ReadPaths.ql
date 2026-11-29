/** @name JavaScript structural read paths @id agent-memory-js/readpaths */
import Paths
from Read r, Function entry, DataFlow::CallNode c, Function op
where root(entry) and c.getEnclosingFunction() = entry and (c = r and op = entry or op = c.getACallee()) and
  (op = r.getEnclosingFunction() or ancestor(op, r.getEnclosingFunction()))
select location(r) as read_at, r.backend() as beta, r.key() as store,
  owner(c) as root, location(c) as root_call, op.toString() as operation,
  "unknown" as iota_k, "scan" as rho_k, "codeql" as via
