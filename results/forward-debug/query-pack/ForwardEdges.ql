/** @name Verified literal forwarding edges @id agent-memory/literal-forwarding */
import AgentCore
from CallNode call, Function destination
where literalForwardEdge(call,destination)
select loc(call) as call_at, destination.getScope().getName() as target_module,
  destination.getName() as target, "literal-forwarder" as via
