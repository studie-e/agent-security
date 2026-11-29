/** @name JavaScript reads reaching model input @id agent-memory-js/r */
import AgentCore
from Read r, int reaches
where (if exists(Llm l | ReadFlow::flow(r.value(), llmInput(l))) then reaches = 1 else reaches = 0)
select location(r) as l, owner(r) as fn, "unknown" as iota_k, "scan" as rho_k,
  "unknown" as delta_k, reaches as to_llm, r.backend() as beta, r.key() as store
