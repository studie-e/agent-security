/** @name File write path variables @id agent-memory-js/file-write-operands */
import AgentCore

from Write w, VarAccess operand
where w.backend() = "file" and operand = w.getArgument(0).asExpr()
select location(w) as l, owner(w) as fn, operand.getName() as path_variable
