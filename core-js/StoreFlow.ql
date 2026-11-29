/** @name JavaScript store-to-store content flow @id agent-memory-js/storeflow
 *
 * Reports content that flows from a Read store into a Write store (memory loop),
 * and from an LLM output into a Write store (model-writes-memory pattern).
 */
import AgentCore

module ModelOutputConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node n) {
    exists(Llm l | n = l or n = l.(API::CallNode).getReturn().getPromised().asSource())
  }
  predicate isSink(DataFlow::Node n) {
    exists(Write w | n = w.data() and resolvedStoreKey(w.key()))
  }
}
module ModelOutputFlow = TaintTracking::Global<ModelOutputConfig>;

from string fromStore, string toStore, string flowKind, string readAt, string writeAt
where
  // Memory loop: read store -> write store
  exists(Read r, Write w, string readKey, string writeKey |
    readKey = r.key() and resolvedStoreKey(readKey) and
    writeKey = w.key() and resolvedStoreKey(writeKey) and
    ReadWriteFlow::flow(r.value(), w.data()) and
    fromStore = r.backend() + ":" + readKey and
    toStore = w.backend() + ":" + writeKey and
    readAt = location(r) and writeAt = location(w) and
    flowKind = "memory->write"
  )
  or
  // LLM output -> write store
  exists(Write w, DataFlow::Node src, string writeKey |
    writeKey = w.key() and resolvedStoreKey(writeKey) and
    ModelOutputConfig::isSource(src) and ModelOutputFlow::flow(src, w.data()) and
    fromStore = "llm:output" and
    toStore = w.backend() + ":" + writeKey and
    readAt = "llm" and writeAt = location(w) and
    flowKind = "llm->write"
  )
select fromStore as from_store, toStore as to_store, flowKind as flow_kind,
  readAt as read_at, writeAt as write_at
