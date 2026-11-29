/** @name Read paths by root and operation @id agent-memory/readpaths */
import python
import AgentCore

predicate readAncestor(Function f, Function target) {
  exists(MemRead r | r.getScope() = target) and pathCalls(f, target)
  or exists(Function middle | pathCalls(f, middle) and readAncestor(middle, target))
}

predicate isRoot(Function e) {
  isToolFunction(e) or isEntryFunction(e) or not exists(CallNode c | pathEdge(c, e))
}

predicate sessionStartVia(Function root, ControlFlowNode site) {
  isEntryFunction(root) and site.getScope() = root and
  not exists(AgentLoop l | l.contains(site.getNode())) and
  exists(AgentLoop loop, CallNode llm | loop.getScope() = root and
    loop.contains(llm.getNode()) and reachesLlm(llm) and
    site.getBasicBlock().dominates(llm.getBasicBlock()))
}

/** Classify this root call only; do not merge contexts from other callers. */
string context(Function e, ControlFlowNode site, Function op) {
  exists(MemRead r | readPath(r, e, site, op)) and (

  if e.getName().regexpMatch(rebuildNamePattern()) or op.getName().regexpMatch(rebuildNamePattern())
  then result = "rebuild"
  else if e.getName().regexpMatch(initNamePattern()) or op.getName().regexpMatch(initNamePattern()) or sessionStartVia(e, site)
  then result = "session-start"
  else if exists(AgentLoop loop | loop.contains(site.getNode()))
  then result = "continuous"
  else if isToolFunction(e)
  then result = "on-demand"
  else result = "other")
}

predicate readPath(MemRead r, Function e, ControlFlowNode site, Function op) {
  isRoot(e) and site.getScope() = e and
  (
    pathEdge(site, op) and (op = r.getScope() or readAncestor(op, r.getScope()))
    or
    site = r and op = e
  )
}

from MemRead r, Function e, ControlFlowNode site, Function op
where readPath(r, e, site, op)
select loc(r) as read_at, r.backend() as beta, r.key() as store,
  e.getName() as root, loc(site) as root_call, op.getName() as operation,
  context(e, site, op) as iota_k, r.strategy() as rho_k,
  concat(edgeKind(site, op), "+") as via
