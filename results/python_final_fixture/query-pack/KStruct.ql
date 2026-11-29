/** @name Structural compression @id agent-memory/kstruct */
import python
import AgentCore
import Compression
from CompressSite k, string th, string m
where
  (if exists(theta(k)) then th = concat(theta(k), "|") else th = "unknown") and
  (if exists(mu(k)) then m = concat(mu(k), "+") else m = "unknown")
select loc(k) as l, k.getScope().getName() as fn, calleeName(k.getNode()) as callee, labels(k) as labels,
  k.nestedFlag() as nested,
  th as theta_j, m as mu_j,
  concat(guardEvidence(k), "|") as guard_evidence
