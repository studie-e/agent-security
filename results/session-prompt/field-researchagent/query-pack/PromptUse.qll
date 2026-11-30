/** Evidence about where read content is used, distinct from session timing and filtering. */
private import AgentCore
private import semmle.python.dataflow.new.internal.DataFlowDispatch as Dispatch

private module Receivers implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) {
    exists(Class cls | literalForwardBinding(cls, _, _) and Dispatch::resolveClassCall(n.asCfgNode(), cls))
  }
  predicate isSink(DataFlow::Node n) {
    exists(DataFlow::MethodCallNode c | n = c.getObject() and literalForwardBinding(_, c.getMethodName(), _))
  }
}
private module ReceiverFlow = DataFlow::Global<Receivers>;

/** Only the returned value crosses the reflective boundary. Resolve the member
 * on a class whose constructed instance can reach this particular receiver. */
private predicate allocatedForwardTarget(DataFlow::MethodCallNode c, Function target) {
  exists(Class cls, DataFlow::Node allocated |
    literalForwardBinding(cls, c.getMethodName(), target) and
    Dispatch::resolveClassCall(allocated.asCfgNode(), cls) and
    ReceiverFlow::flow(allocated, c.getObject())
  )
}

predicate allocatedForwardReturn(DataFlow::Node value, DataFlow::Node call) {
  exists(Function target, Return ret |
    allocatedForwardTarget(call, target) and
    ret.getScope() = target and value.asExpr() = ret.getValue()
  )
}

private predicate namedBuilder(Function f) {
  f.getName().regexpMatch("(build|compose|assemble|render|make)_system_prompt")
}

/** Only unambiguous literal message dictionaries with an explicit system role. */
private Expr systemContent(Dict message) {
  exists(KeyValuePair role, KeyValuePair content |
    role = message.getAnItem() and role.getKey().(StringLiteral).getText() = "role" and
    role.getValue().(StringLiteral).getText() = "system" and
    content = message.getAnItem() and content.getKey().(StringLiteral).getText() = "content" and
    result = content.getValue() and
    forall(DictItem item | item = message.getAnItem() |
      item instanceof KeyValuePair and item.(KeyValuePair).getKey() instanceof StringLiteral and
      (item.(KeyValuePair).getKey().(StringLiteral).getText() = "role" implies item = role) and
      (item.(KeyValuePair).getKey().(StringLiteral).getText() = "content" implies item = content))
  )
}

predicate promptUse(DataFlow::Node n, string evidence) {
  exists(Dict message | n.asExpr() = systemContent(message) and evidence = "system-message-content")
  or
  exists(Return ret, Function f |
    ret.getScope() = f and namedBuilder(f) and
    n.asExpr() = ret.getValue() and evidence = "named-builder-return"
  )
  or
  exists(AssignStmt assignment, Function builder |
    assignment.getATarget() instanceof Attribute and n.asExpr() = assignment.getValue() and
    namedBuilder(builder) and
    (Dispatch::resolveCall(n.asCfgNode(), builder, _) or allocatedForwardTarget(n, builder)) and
    evidence = "named-builder-field-write"
  )
  or
  exists(LlmApiCall call, Attribute method |
    method = call.asExpr().(Call).getFunc() and (
      method.getObject().(Attribute).getName() = "messages" and n = call.getArgByName("system") or
      method.getObject().(Attribute).getName() = "responses" and n = call.getArgByName("instructions")
    ) and evidence = "sdk-system-argument"
  )
  or
  exists(LlmApiCall call, Expr sequence, Expr element, Dict message |
    sequence = call.getArgByName("messages").asExpr() and
    (element = sequence.(List).getAnElt() or element = sequence.(Tuple).getAnElt()) and
    message = element and
    n.asExpr() = systemContent(message) and evidence = "sdk-system-message"
  )
}
