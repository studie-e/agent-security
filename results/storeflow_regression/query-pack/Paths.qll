import AgentCore
predicate target(Function f) {
  exists(Write w | w.getEnclosingFunction() = f) or exists(Read r | r.getEnclosingFunction() = f)
}
predicate ancestor(Function f, Function t) {
  target(t) and calls(f, t)
  or exists(Function mid | calls(f, mid) and ancestor(mid, t))
}
predicate root(Function f) { not exists(DataFlow::CallNode c | c.getACallee() = f) }
