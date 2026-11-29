/** @name Liệt kê đường ghi theo (điểm vào, thao tác) @id agent-memory/writepaths */
import python
import AgentCore

predicate isRoot(Function e) { isToolFunction(e) or isEntryFunction(e) or not exists(CallNode c | pathEdge(c, e)) }

int inLoop(CallNode c) {
  if exists(For loop | loop.contains(c.getNode())) then result = 1 else result = 0
}

from MemWrite w, Function e, CallNode c, Function op
where
  exists(MemRead r | r.key() = w.key() and r.backend() = w.backend()) and
  isRoot(e) and c.getScope() = e and pathEdge(c, op) and
  (op = w.getScope() or pathAncestor(op, w.getScope()))
select loc(w) as write_at, w.key() as store, e.getName() as root, loc(c) as root_call, op.getName() as operation,
  concat(edgeKind(c, op), "+") as via,
  concat(selector(c), "|") as selector,
  inLoop(c) as in_loop
