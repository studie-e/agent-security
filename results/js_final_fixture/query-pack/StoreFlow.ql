/** @name JavaScript store-to-store content flow @id agent-memory-js/storeflow */
import AgentCore
from Read r, Write w
where ReadWriteFlow::flow(r.value(), w.data())
select r.backend() + ":" + r.key() as from_store, w.backend() + ":" + w.key() as to_store,
  location(r) as read_at, location(w) as write_at
