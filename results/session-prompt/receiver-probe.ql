/** Receiver provenance on the Hermes snapshot; independent of the content-flow analysis. */
import AgentCore
import semmle.python.dataflow.new.internal.DataFlowDispatch as D

private Class owner() { result.getName() = "AIAgent" }
private predicate use(DataFlow::Node n) {
  exists(Attribute a | n.asExpr() = a.getObject() and
    (a.getName() = "_build_system_prompt" or a.getName() = "_cached_system_prompt"))
}
module C implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) { D::resolveClassCall(n.asCfgNode(), owner()) }
  predicate isSink(DataFlow::Node n) { use(n) }
}
module F = DataFlow::Global<C>;
from DataFlow::Node n, int allocation, int tracked
where use(n) and
  (if F::flow(_,n) then allocation=1 else allocation=0) and
  (if n=D::classInstanceTracker(owner()) then tracked=1 else tracked=0)
select loc(n.asCfgNode()) as site, allocation, tracked
