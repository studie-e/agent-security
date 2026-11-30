/** Diagnostic checkpoints for one path in the Hermes source snapshot. */
import AgentCore

private Function owner(string name) {
  result.getLocation().getFile().getRelativePath() = "trajectory_compressor.py" and result.getName() = name
}

private DataFlow::Node param(string fn, string name) {
  result.(DataFlow::ParameterNode).getParameter() = owner(fn).getArgByName(name)
}

private DataFlow::Node point(int i) {
  result.getLocation().getFile().getRelativePath() = "trajectory_compressor.py" and (
    i = 0 and exists(Return r | r.getScope() = owner("_load_jsonl") and result.asExpr() = r.getValue()) or
    i = 1 and result.getLocation().getStartLine() = 629 and calleeName(result.asExpr().(Call)) = "_load_jsonl" or
    i = 2 and exists(Tuple t | t.getLocation().getStartLine() = 629 and result.asExpr() = t.getElt(2)) or
    i = 3 and result.getLocation().getStartLine() = 652 and result.asExpr().(Name).getId() = "item" and
      exists(Starred s | s.getValue() = result.asExpr()) or
    i = 4 and result = param("_process_one", "entry") or
    i = 5 and result = param("process_entry_async", "entry") or
    i = 6 and result = param("compress_trajectory_async", "trajectory") or
    i = 7 and result = param("_extract_turn_content_for_summary", "trajectory") or
    i = 8 and exists(Return r | r.getScope() = owner("_extract_turn_content_for_summary") and result.asExpr() = r.getValue()) or
    i = 9 and result = param("_generate_summary_async", "content") or
    i = 10 and exists(LlmApiCall l | l.getScope() = owner("_generate_summary_async") and result.asExpr() = l.asExpr().(Call).getKwargs())
  )
}

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) { n = point(_) }
  predicate isSink(DataFlow::Node n) { n = point(_) }
  predicate isAdditionalFlowStep(DataFlow::Node a, DataFlow::Node b) { agentTaintStep(a,b) }
}
module Flow = TaintTracking::Global<Config>;
from int a, int b, int found
where a in [0 .. 9] and b in [1 .. 10] and (a+1=b or a=0 and b=10) and
  (if not exists(point(a)) or not exists(point(b)) then found = -1
   else if Flow::flow(point(a), point(b)) then found = 1 else found = 0)
select a, b, found order by a,b
