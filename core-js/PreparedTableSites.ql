/**
 * @name Table references in prepared SQL literals and templates
 * @id agent-memory-js/prepared-table-sites
 * Structural candidates. A method named prepare alone does not prove the driver or database identity.
 */
import AgentCore

Expr part(Expr sql) {
  result = sql or result = part(sql.(AddExpr).getAnOperand())
}

string fragment(Expr e) {
  result = e.(StringLiteral).getValue() or
  result = e.(TemplateLiteral).getAnElement().(TemplateElement).getValue()
}

string namedOwner(Function f) {
  if exists(f.getName()) then result = f.getName() else result = namedOwner(f.getEnclosingContainer().(Function))
}

string scopeName(DataFlow::MethodCallNode c) {
  if exists(namedOwner(c.getEnclosingFunction())) then result = namedOwner(c.getEnclosingFunction())
  else result = "<module-or-anonymous>"
}

string prefix(Expr sql) {
  result = sql.(StringLiteral).getValue() or
  result = sql.(TemplateLiteral).getElement(0).(TemplateElement).getValue() or
  result = prefix(sql.(AddExpr).getLeftOperand())
}

from DataFlow::MethodCallNode call, Expr expression, Expr method, string clause, string tableKey, string verb
where
  call.getMethodName() = "prepare" and expression = part(call.getArgument(0).asExpr()) and
  method = call.asExpr().(CallExpr).getCallee().(PropAccess).getPropertyNameExpr() and
  verb = prefix(call.getArgument(0).asExpr()).regexpCapture("(?is)\\s*(insert|replace|delete|select)\\b.*", 1).toLowerCase() and
  clause = ["into", "from"] and
  (
    tableKey = "literal:" + fragment(expression).regexpCapture(
        "(?is).*?\\b" + clause + "\\s+([a-zA-Z_][a-zA-Z_0-9]*)\\b.*", 1)
    or
    exists(TemplateLiteral tpl, int i, VarAccess v |
      tpl = expression and
      tpl.getElement(i).(TemplateElement).getValue().regexpMatch("(?is).*\\b" + clause + "\\s+") and
      v = tpl.getElement(i + 1) and tableKey = "variable:" + v.getName()
    )
  )
select method.getFile().getRelativePath() + ":" + method.getLocation().getStartLine() as l,
  scopeName(call) as fn, verb, clause, tableKey as table_key
