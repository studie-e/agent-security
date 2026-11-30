/** Diagnostic on a specific source snapshot. Production rules do not use these locations. */
import AgentCore
private predicate at(DataFlow::Node n,string file,int line) {
  n.getLocation().getFile().getRelativePath() = file and n.getLocation().getStartLine() = line
}
private DataFlow::Node point(int i) {
  exists(string s, string p | s = "tools/memory_tool_store.py" and p = "agent/system_prompt.py" |
    i=0 and at(result,s,697) and result.(DataFlow::MethodCallNode).getMethodName()="read_text" or
    i=1 and result.getScope().getName()="_read_file" and result.getLocation().getFile().getRelativePath()=s and
      exists(Return ret | result.asExpr()=ret.getValue() and ret.getScope()=result.getScope()) or
    i=2 and at(result,s,258) and result.(DataFlow::MethodCallNode).getMethodName()="_render_block" or
    i=3 and at(result,s,658) and result.(DataFlow::MethodCallNode).getMethodName()="get" or
    i=4 and at(result,p,542) and result.(DataFlow::MethodCallNode).getMethodName()="format_for_system_prompt" or
    i=5 and at(result,p,800) and calleeName(result.asExpr().(Call))="_memory_parts" or
    i=6 and result.getLocation().getFile().getRelativePath()=p and result.getScope().getName()="build_system_prompt" and
      exists(Return ret | result.asExpr()=ret.getValue() and ret.getScope()=result.getScope()) or
    i=7 and at(result,"agent/conversation_loop.py",918) and result.(DataFlow::MethodCallNode).getMethodName()="_build_system_prompt" or
    i=8 and at(result,"agent/chat_completion_helpers.py",2147) and result.asExpr().(Name).getId()="effective_system"
  )
}
module C implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) { n=point(_) }
  predicate isSink(DataFlow::Node n) { n=point(_) }
  predicate isAdditionalFlowStep(DataFlow::Node a,DataFlow::Node b) { agentTaintStep(a,b) }
}
module F = TaintTracking::Global<C>;
from int a,int b,int reached
where a in [0 .. 7] and b in [1 .. 8] and (b=a+1 or a=0 and b in [6 .. 8]) and
  (if not exists(point(a)) or not exists(point(b)) then reached = -1
   else if F::flow(point(a),point(b)) then reached = 1 else reached = 0)
select a,b,reached order by a,b
