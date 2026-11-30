/** Kiểm kê cấu trúc (không dùng taint) */
import python
import AgentCore

from string kind, string l, string fn, string info
where
  exists(MemWrite w | kind = "W" and l = loc(w) and fn = w.getScope().getName() and info = w.backend() + ":" + w.key() + " " + w.mode())
  or
  exists(MemRead r | kind = "R" and l = loc(r) and fn = r.getScope().getName() and
    info = r.backend() + ":" + r.key() + " " + r.strategy() + " ι=" +
      concat(string i | isSessionStart(r) and i = "session-start" or viaTool(r) and i = "on-demand" or isContinuous(r) and i = "continuous" or isRebuild(r) and i = "rebuild" | i, "+"))
  or
  exists(CompressSite k | kind = "K" and l = loc(k) and fn = k.getScope().getName() and info = calleeName(k.getNode()) + " nested=" + k.nestedFlag())
  or
  exists(ControlFlowNode s, string be, string key, string how | deleteOp(s, be, key, how) and kind = "Omega" and l = loc(s) and fn = s.getScope().getName() and info = be + ":" + key + " " + how)
  or
  exists(LlmApiCall c | kind = "LLM" and l = loc(c.asCfgNode()) and fn = c.getScope().getName() and info = "")
  or
  exists(Function f | isToolFunction(f) and kind = "TOOL" and l = f.getLocation().getFile().getRelativePath() + ":" + f.getLocation().getStartLine() and fn = f.getName() and info = "")
  or
  exists(AgentLoop a | kind = "LOOP" and l = a.getLocation().getFile().getRelativePath() + ":" + a.getLocation().getStartLine() and fn = a.getScope().getName() and info = "")
select kind, l, fn, info
