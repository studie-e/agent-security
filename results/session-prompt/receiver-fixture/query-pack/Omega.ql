/** @name Ω @id agent-memory/omega */
import python
import AgentCore

from ControlFlowNode s, string be, string key, string how, int reach
where deleteOp(s, be, key, how) and (if reachableFromEntry(s) then reach = 1 else reach = 0)
select loc(s) as l, s.getScope().getName() as fn, be as beta, key as store, how as how_deleted, reach as reachable
