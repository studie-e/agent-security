/** @name JavaScript structural write paths @id agent-memory-js/writepaths */
import Paths
from Write w, Function entry, DataFlow::CallNode c, Function op
where root(entry) and c.getEnclosingFunction() = entry and (c = w and op = entry or op = c.getACallee()) and
  (op = w.getEnclosingFunction() or ancestor(op, w.getEnclosingFunction()))
select location(w) as write_at, w.key() as store, owner(c) as root,
  location(c) as root_call, op.toString() as operation, "codeql" as via
