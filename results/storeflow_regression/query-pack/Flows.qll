/** Flows.qll — taint configurations for JS/TS agent memory analysis.
 *
 * ReadConfig:      Read store values -> LLM inputs
 * ReadWriteConfig: Read store values -> Write store data (store-to-store loop)
 *
 * Taint for model-output->write is computed only in StoreFlow.ql, not here,
 * to prevent combinatorial explosion in W.ql on large codebases.
 */
import AgentCore
