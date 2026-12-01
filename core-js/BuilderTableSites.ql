/** @name Literal table arguments to SQL query builders @id agent-memory-js/builder-table-sites */
import AgentCore

from DataFlow::MethodCallNode call, string operation, string tableName
where
  operation = call.getMethodName() and operation = ["insertInto", "selectFrom", "updateTable", "deleteFrom"] and
  tableName = call.getArgument(0).asExpr().(StringLiteral).getValue()
select location(call) as l, owner(call) as fn, operation, tableName as table_name
