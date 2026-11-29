/** @name Φ_W @id agent-memory/w */
import python
import AgentCore
import Flows

string writeSources(MemWrite w) {
  result = concat(string kind | exists(DataFlow::Node s |
    isSourceOfKind(s, kind) and AgentFlow::flow(s, w.data())) | kind, "+")
}

from MemWrite w, string kch, string srcs, string tau, string phi, string why, int alpha
where
  (if exists(channel(w)) then kch = concat(channel(w), "+") else kch = "-") and
  (if writeSources(w) != "" then srcs = writeSources(w) else srcs = "-") and
  (if exists(DataFlow::Node s | isSourceOfKind(s, untrusted()) and AgentFlow::flow(s, w.data())) then tau = "1" else tau = "0") and
  (if llmGated(w, _) then (phi = "LLM" and why = concat(string y | llmGated(w, y) | y, ";")) else (phi = "1" and why = "-")) and
  (if unprotected(w) then alpha = 0 else alpha = 1)
select loc(w) as l, w.getScope().getName() as fn, kch as k_i, srcs as sources, tau as tau_i, phi as phi_i, why as phi_why,
  w.backend() as beta, w.mode() as sigma, alpha as alpha_i, w.key() as store
