/** @name JavaScript structural inventory @id agent-memory-js/structure */
import AgentCore
from string kind, DataFlow::CallNode c
where kind = "W" and c instanceof Write or kind = "R" and c instanceof Read
  or kind = "LLM" and c instanceof Llm or kind = "K" and c instanceof Compress
  or kind = "Omega" and c instanceof Delete
select kind, location(c) as l, owner(c) as fn, c.getCalleeName() as api
