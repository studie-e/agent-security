/** @name Luồng liên kho @id agent-memory/storeflow */
import python
import AgentCore
import Flows

from MemRead r, MemWrite w
where AgentFlow::flow(r.node(), w.data())
select r.backend() + ":" + r.key() as from_store, w.backend() + ":" + w.key() as to_store, loc(r) as read_at, loc(w) as write_at
