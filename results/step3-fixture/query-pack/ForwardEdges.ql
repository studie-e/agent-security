/** @name Verified literal forwarding edges @id agent-memory/literal-forwarding */
import AgentCore
from CallNode call, Function target
where literalForwardEdge(call,target)
select loc(call) as call_at, target.getScope().getName() as target_module,
  target.getName() as target, "literal-forwarder" as via
