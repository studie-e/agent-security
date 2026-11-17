/** @name Liệt kê đường ghi theo (điểm vào, thao tác) @id agent-memory/writepaths */
import python
import AgentCore

predicate isRoot(Function e) { isToolFunction(e) or isEntryFunction(e) or not exists(CallNode c | edge(c, e)) }

from MemWrite w, Function e, CallNode c, Function op
where
  exists(MemRead r | r.key() = w.key() and r.backend() = w.backend()) and
  isRoot(e) and c.getScope() = e and edge(c, op) and
  (op = w.getScope() or ancestorOf(op, w.getScope()))
select loc(w) as write_at, w.key() as store, e.getName() as root, loc(c) as root_call, op.getName() as operation
