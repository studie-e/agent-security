/** @name Forwarder model diagnostics @id agent-memory/forwarder-diagnostics */
import AgentCore
from string kind, string name, string detail
where
  exists(Function f, int m, int n | reflectiveResolver(f,m,n) and kind="resolver" and
    name=f.getName() and detail=m+":"+n)
  or exists(Function f, int m, int n | forwardingFactory(f,m,n) and kind="factory" and
    name=f.getName() and detail=m+":"+n)
  or exists(Function f | kind="function" and name=f.getName() and detail=f.getScope().getName())
select kind,name,detail
