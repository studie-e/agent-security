/** Fixed tuple values unpacked into positional parameters of a resolved Python call. */
private import python
private import semmle.python.dataflow.new.DataFlow
private import semmle.python.dataflow.new.internal.DataFlowDispatch as Dispatch

private module Tuples implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) {
    exists(Tuple t | n.asExpr() = t and not t.getAnElt() instanceof Starred)
  }
  predicate isSink(DataFlow::Node n) {
    exists(Call c | n.asExpr() = c.getStarargs())
  }
}
private module TupleValues = DataFlow::Global<Tuples>;

private predicate receiverOffset(CallNode c, Function f, int offset) {
  exists(Dispatch::CallType kind | Dispatch::resolveCall(c, f, kind) |
    (kind instanceof Dispatch::CallTypeNormalMethod or kind instanceof Dispatch::CallTypeClassMethod) and offset = 1
    or
    (kind instanceof Dispatch::CallTypePlainFunction or kind instanceof Dispatch::CallTypeStaticMethod or
     kind instanceof Dispatch::CallTypeMethodAsPlainFunction) and offset = 0
  )
  or
  // A comprehension has its own scope but captures the enclosing method's receiver.
  exists(Function outer, Class cls, Attribute method |
    not Dispatch::resolveCall(c, _, _) and offset = 1 and
    outer = c.getScope().getScope*() and outer.getScope() = cls and
    method = c.getNode().getFunc() and method.getObject().(Name).getVariable() = outer.getArg(0).getVariable() and
    not exists(outer.getADecorator()) and f = cls.getAMethod() and f.getName() = method.getName() and
    not exists(f.getADecorator())
  )
}

predicate tupleArgumentStep(DataFlow::Node value, DataFlow::Node parameter) {
  exists(CallNode c, Call invoke, Function f, Tuple tuple,
         int prefix, int offset, int slot, Starred star |
    invoke = c.getNode() and star = invoke.getPositionalArg(prefix) and
    not exists(Starred other | other = invoke.getAPositionalArg() and other != star) and
    not exists(invoke.getPositionalArg(prefix + 1)) and
    receiverOffset(c, f, offset) and
    // A shortcut into a formal parameter must not propagate a return into an unrelated caller.
    not exists(CallNode other | other != c and receiverOffset(other, f, _)) and
    TupleValues::flow(DataFlow::exprNode(tuple), DataFlow::exprNode(star.getValue())) and
    value.asExpr() = tuple.getElt(slot) and
    parameter.(DataFlow::ParameterNode).getParameter() = f.getArg(offset + prefix + slot)
  )
}
