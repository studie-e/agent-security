import AgentCore
module ModelOutputConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) {
    exists(Llm l | n = l or n = l.(API::CallNode).getReturn().getPromised().asSource())
  }
  predicate isSink(DataFlow::Node n) { exists(Write w | n = w.data()) }
}
module ModelOutputFlow = TaintTracking::Global<ModelOutputConfig>;
string writeSource(Write w) {
  exists(Read r | ReadWriteFlow::flow(r.value(), w.data())) and result = "memory"
  or exists(DataFlow::Node n | ModelOutputConfig::isSource(n) and ModelOutputFlow::flow(n, w.data())) and result = "llm"
}
