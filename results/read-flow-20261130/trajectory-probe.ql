/** Diagnostic on the Hermes snapshot. These locations are not production rules. */
import AgentCore

private Function inFile(string name) {
  result.getLocation().getFile().getRelativePath() = "trajectory_compressor.py" and
  result.getName() = name
}

private DataFlow::Node checkpoint(string label) {
  label = "open JSONL" and result = API::builtin("open").getACall() and
    result.getScope() = inFile("_load_jsonl")
  or label = "JSON decoder argument" and
    exists(API::CallNode decode | decode = API::moduleImport("json").getMember("loads").getACall() and
      decode.getScope() = inFile("_load_jsonl") and result = decode.getArg(0))
  or label = "returned entries" and exists(Return ret |
    ret.getScope() = inFile("_load_jsonl") and result.asExpr() = ret.getValue())
  or label = "summary content" and
    result.(DataFlow::ParameterNode).getParameter() = inFile("_generate_summary_async").getArgByName("content")
  or label = "request prompt" and
    result.(DataFlow::ParameterNode).getParameter() = inFile("_summary_request").getArgByName("prompt")
  or label = "SDK kwargs" and exists(LlmApiCall l |
    l.getScope() = inFile("_generate_summary_async") and result.asExpr() = l.asExpr().(Call).getKwargs())
}

module ProbeConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) { n = checkpoint(_) }
  predicate isSink(DataFlow::Node n) { n = checkpoint(_) }
  predicate isAdditionalFlowStep(DataFlow::Node a, DataFlow::Node b) { agentTaintStep(a, b) }
}
module Probe = TaintTracking::Global<ProbeConfig>;

from string start, string finish, DataFlow::Node src, DataFlow::Node dst, int reached
where
  src = checkpoint(start) and dst = checkpoint(finish) and
  (
    start = "open JSONL" and finish = "JSON decoder argument" or
    start = "JSON decoder argument" and finish = "returned entries" or
    start = "returned entries" and finish = "summary content" or
    start = "summary content" and finish = "request prompt" or
    start = "request prompt" and finish = "SDK kwargs"
  ) and
  (if Probe::flow(src, dst) then reached = 1 else reached = 0)
select start, finish, reached
