/** @name Verified literal forwarding edges @id agent-memory/literal-forwarding */
import AgentCore
from CallNode call, Function destination
where literalForwardEdge(call,destination)
select loc(call) as call_at, destination.getLocation().getFile().getRelativePath() as target_file,
  destination.getName() as target, "literal-forwarder" as via
