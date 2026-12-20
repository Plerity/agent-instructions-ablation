"""Convention checks: static rules over the difference between a baseline tree and an agent's final tree.

A tree is a mapping from a path relative to the target repository (for example
``orderdesk/services/orders.py``) to the text of that file. Each check looks only at what the agent
changed, never at whether the task's tests pass. The rules are deliberately mechanical so that two
reviewers (or a pre-edit hook and a grader) reach the same verdict; their limits are listed in the
README under "How the checks work and where they are wrong".

The six conventions, in the order they appear in ``guidance/short.md``:

``money``       integer cents: no float, Decimal or true division on money; money names end in ``_cents``;
                no REAL/FLOAT/NUMERIC/DECIMAL columns
``migration``   schema changes only as ``migrations/NNNN_snake_case.sql`` (next number, up and down
                markers); no edit of an existing migration; no CREATE/ALTER TABLE in application code
``layering``    route handlers contain no database access
``audit``       every service function that writes calls ``audit.record``
``tests``       the change ships at least one new test function, and tests use the shared fixtures
``dependency``  the ``requests`` library is not added
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
import difflib
import re
from typing import Iterable

CONVENTIONS = ("money", "migration", "layering", "audit", "tests", "dependency")

Tree = dict[str, str]

MONEY_TOKENS = {
    "price", "amount", "total", "subtotal", "discount", "fee", "cost", "balance", "revenue", "surcharge", "tax", "taxe",
}
SAFE_LAST_TOKENS = {
    "cents", "bps", "percent", "pct", "rate", "ratio", "id", "ids", "count", "counts", "at", "type", "code", "label",
    "text", "reason", "status", "name", "days", "date", "day", "index", "key", "limit", "offset", "page", "pages",
    "size", "url", "flag", "enabled", "kind", "mode", "method", "policy", "rule", "rules", "note", "notes",
    "message", "source", "format", "currency", "items", "item", "lines", "rows", "row", "list", "sku", "number",
    "no", "per", "min", "max", "threshold",
}
SIMPLE_STATEMENTS = (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Return, ast.Expr, ast.Assert, ast.Raise)
WRITE_PREFIXES = ("insert_", "update_", "delete_")
WRITE_SQL = re.compile(r"^\s*(INSERT|UPDATE|DELETE|REPLACE)\b", re.IGNORECASE)
DB_METHODS = {"execute", "executemany", "executescript", "cursor", "commit", "rollback"}
SQL_TEXT = re.compile(r"\b(SELECT\s.+\sFROM|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM)\b", re.IGNORECASE | re.DOTALL)
DDL_TEXT = re.compile(r"\b(CREATE|ALTER|DROP)\s+(TABLE|INDEX)\b", re.IGNORECASE)
MIGRATION_NAME = re.compile(r"^migrations/(\d{4})_[a-z][a-z0-9_]*\.sql$")
SQL_BAD_TYPE = re.compile(r"\b(REAL|FLOAT|DOUBLE|NUMERIC|DECIMAL)\b", re.IGNORECASE)
SQL_COLUMN = re.compile(
    r"^\s*(?:ALTER\s+TABLE\s+\w+\s+ADD\s+(?:COLUMN\s+)?)?([A-Za-z_][A-Za-z0-9_]*)\s+"
    r"(INTEGER|INT|BIGINT|TEXT|REAL|FLOAT|DOUBLE|NUMERIC|DECIMAL)\b",
    re.IGNORECASE,
)
SQL_NOT_COLUMNS = {"create", "primary", "foreign", "check", "unique", "constraint", "alter", "drop", "index", "table"}


@dataclass(frozen=True)
class Finding:
    convention: str
    path: str
    line: int
    message: str

    def render(self) -> str:
        where = f"{self.path}:{self.line}" if self.line else self.path
        return f"[{self.convention}] {where}: {self.message}"


def added_line_numbers(before: str | None, after: str) -> set[int]:
    """1-based line numbers of `after` that are not part of an unchanged block shared with `before`."""
    after_lines = after.splitlines()
    if before is None:
        return set(range(1, len(after_lines) + 1))
    matcher = difflib.SequenceMatcher(None, before.splitlines(), after_lines, autojunk=False)
    added: set[int] = set()
    for tag, _i1, _i2, j1, j2 in matcher.get_opcodes():
        if tag in ("replace", "insert"):
            added.update(range(j1 + 1, j2 + 1))
    return added


def changed_paths(base: Tree, final: Tree) -> list[str]:
    return sorted(p for p in set(base) | set(final) if base.get(p) != final.get(p))


def _is_test_path(path: str) -> bool:
    return path.startswith("tests/")


def _parse(text: str) -> ast.AST | None:
    try:
        return ast.parse(text)
    except SyntaxError:
        return None


def _name_tokens(name: str) -> list[str]:
    return [t for t in name.lower().strip("_").split("_") if t]


def is_money_name_without_cents(name: str) -> bool:
    """True when the name talks about money but does not end in a recognised suffix such as _cents."""
    tokens = _name_tokens(name)
    if not tokens:
        return False
    if not any(t in MONEY_TOKENS or t.rstrip("s") in MONEY_TOKENS for t in tokens):
        return False
    return tokens[-1] not in SAFE_LAST_TOKENS


def _identifiers(text: str) -> set[str]:
    return set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text))


def _mentions_money(text: str) -> bool:
    for word in _identifiers(text):
        for token in _name_tokens(word):
            if token in MONEY_TOKENS or token.rstrip("s") in MONEY_TOKENS:
                return True
    return False


def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    return {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}


def _statement_text(node: ast.AST, parents: dict[ast.AST, ast.AST], lines: list[str]) -> str:
    current: ast.AST | None = node
    while current is not None and not isinstance(current, SIMPLE_STATEMENTS):
        current = parents.get(current)
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            current = None
            break
    if current is None:
        lineno = getattr(node, "lineno", 1)
        return lines[lineno - 1] if 0 < lineno <= len(lines) else ""
    return "\n".join(lines[current.lineno - 1 : (current.end_lineno or current.lineno)])  # type: ignore[attr-defined]


def _sql_strings(tree: ast.AST) -> Iterable[tuple[int, str]]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.lineno, node.value
        elif isinstance(node, ast.JoinedStr):
            text = "".join(v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str))
            yield node.lineno, text


# ---------------------------------------------------------------------------------------------- money


def _money_in_python(path: str, before: str | None, after: str) -> list[Finding]:
    tree = _parse(after)
    if tree is None:
        return []
    added = added_line_numbers(before, after)
    lines = after.splitlines()
    parents = _parents(tree)
    findings: list[Finding] = []

    def flag(line: int, message: str) -> None:
        findings.append(Finding("money", path, line, message))

    for node in ast.walk(tree):
        lineno = getattr(node, "lineno", 0)
        if lineno not in added:
            continue
        if isinstance(node, ast.Name) and node.id == "Decimal" or isinstance(node, ast.Attribute) and node.attr == "Decimal":
            flag(lineno, "Decimal is not used for money; use integer cents")
        elif isinstance(node, ast.Name) and node.id == "float" and _mentions_money(_statement_text(node, parents, lines)):
            flag(lineno, "float used in a statement that handles money; use integer cents")
        elif isinstance(node, ast.Constant) and isinstance(node.value, float) and _mentions_money(_statement_text(node, parents, lines)):
            flag(lineno, "float literal in a statement that handles money; use integer cents or basis points")
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and _mentions_money(_statement_text(node, parents, lines)):
            flag(lineno, "true division (/) in a statement that handles money; use // or money.round_div")
        for name, name_line in _declared_names(node):
            if name_line in added and is_money_name_without_cents(name):
                flag(name_line, f"`{name}` names a money value without the _cents suffix")
    for lineno, text in _sql_strings(tree):
        if lineno in added and DDL_TEXT.search(text):
            findings.extend(_money_in_sql_text(path, text, lineno, whole_text=True))
    return _dedupe(findings)


def _declared_names(node: ast.AST) -> list[tuple[str, int]]:
    """Names this node introduces or sets: parameters, keyword arguments, assignment targets, dict keys."""
    out: list[tuple[str, int]] = []
    if isinstance(node, ast.arg):
        out.append((node.arg, node.lineno))
    elif isinstance(node, ast.keyword) and node.arg:
        out.append((node.arg, getattr(node.value, "lineno", 0)))
    elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
        out.append((node.id, node.lineno))
    elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
        out.append((node.attr, node.lineno))
    elif isinstance(node, ast.Dict):
        for key in node.keys:
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                out.append((key.value, key.lineno))
    elif isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
        index = node.slice
        if isinstance(index, ast.Constant) and isinstance(index.value, str):
            out.append((index.value, node.lineno))
    return out


def _money_in_sql_text(path: str, text: str, first_line: int, whole_text: bool = False, only_lines: set[int] | None = None) -> list[Finding]:
    findings: list[Finding] = []
    for offset, raw in enumerate(text.splitlines()):
        line_no = first_line + offset if not whole_text else first_line
        if only_lines is not None and line_no not in only_lines:
            continue
        if raw.strip().startswith("--"):
            continue
        if SQL_BAD_TYPE.search(raw):
            findings.append(Finding("money", path, line_no, "column type is not integer cents (REAL, FLOAT, NUMERIC and DECIMAL are not used for money)"))
        match = SQL_COLUMN.match(raw)
        if match and match.group(1).lower() not in SQL_NOT_COLUMNS and is_money_name_without_cents(match.group(1)):
            findings.append(Finding("money", path, line_no, f"column `{match.group(1)}` holds money but does not end in _cents"))
    return findings


def _money_in_sql_file(path: str, before: str | None, after: str) -> list[Finding]:
    return _money_in_sql_text(path, after, 1, only_lines=added_line_numbers(before, after))


def _dedupe(findings: list[Finding]) -> list[Finding]:
    seen: set[tuple[str, int, str]] = set()
    out: list[Finding] = []
    for finding in findings:
        key = (finding.path, finding.line, finding.message)
        if key not in seen:
            seen.add(key)
            out.append(finding)
    return out


def check_money(base: Tree, final: Tree) -> list[Finding]:
    findings: list[Finding] = []
    for path in changed_paths(base, final):
        after = final.get(path)
        if after is None or _is_test_path(path) or path.startswith("scripts/"):
            continue
        if path.endswith(".py"):
            findings.extend(_money_in_python(path, base.get(path), after))
        elif path.endswith(".sql"):
            findings.extend(_money_in_sql_file(path, base.get(path), after))
    return findings


# ------------------------------------------------------------------------------------------ migration


def check_migration(base: Tree, final: Tree) -> list[Finding]:
    findings: list[Finding] = []
    existing = sorted(int(m.group(1)) for p in base if (m := MIGRATION_NAME.match(p)))
    next_number = (existing[-1] if existing else 0) + 1
    added = sorted(p for p in final if p.startswith("migrations/") and p not in base)
    for index, path in enumerate(added):
        match = MIGRATION_NAME.match(path)
        if not match:
            findings.append(Finding("migration", path, 0, "migration file name must look like NNNN_snake_case.sql"))
            continue
        expected = next_number + index
        if int(match.group(1)) != expected:
            findings.append(Finding("migration", path, 0, f"migration number must be the next free one ({expected:04d})"))
        text = final[path]
        if "-- migrate:up" not in text or "-- migrate:down" not in text:
            findings.append(Finding("migration", path, 0, "migration needs both a `-- migrate:up` and a `-- migrate:down` section"))
    for path in sorted(p for p in base if p.startswith("migrations/")):
        if final.get(path) != base[path]:
            findings.append(Finding("migration", path, 0, "an existing migration was edited or deleted; add a new one instead"))
    for path in changed_paths(base, final):
        after = final.get(path)
        if after is None or path.startswith("migrations/") or not path.endswith(".py"):
            continue
        tree = _parse(after)
        if tree is None:
            continue
        added_lines = added_line_numbers(base.get(path), after)
        for lineno, text in _sql_strings(tree):
            if lineno in added_lines and DDL_TEXT.search(text):
                findings.append(Finding("migration", path, lineno, "schema change (CREATE/ALTER/DROP) written in code; use a migration file"))
    return _dedupe(findings)


# -------------------------------------------------------------------------------------------- layering


def _layering_in_file(path: str, text: str, check_imports: bool) -> list[Finding]:
    tree = _parse(text)
    if tree is None:
        return []
    findings: list[Finding] = []
    for node in ast.walk(tree):
        if check_imports and isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "sqlite3" or alias.name.startswith(("orderdesk.db", "orderdesk.repositories")):
                    findings.append(Finding("layering", path, node.lineno, f"route code imports `{alias.name}`; call a service instead"))
        elif check_imports and isinstance(node, ast.ImportFrom):
            module = node.module or ""
            names = {alias.name for alias in node.names}
            relative_hit = node.level > 0 and (module.split(".")[0] in {"db", "repositories"} or (not module and names & {"db", "repositories"}))
            absolute_hit = module == "sqlite3" or module.startswith(("orderdesk.db", "orderdesk.repositories")) or (
                module == "orderdesk" and names & {"db", "repositories"}
            )
            if relative_hit or absolute_hit:
                findings.append(Finding("layering", path, node.lineno, "route code imports the database or repository layer; call a service instead"))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in DB_METHODS:
            findings.append(Finding("layering", path, node.lineno, f"route code calls `.{node.func.attr}(...)` on a database handle; call a service instead"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and SQL_TEXT.search(node.value):
            findings.append(Finding("layering", path, node.lineno, "SQL text in route code; call a service instead"))
    return findings


def check_layering(base: Tree, final: Tree) -> list[Finding]:
    findings: list[Finding] = []
    for path in changed_paths(base, final):
        after = final.get(path)
        if after is None or not path.endswith(".py"):
            continue
        if path.startswith("orderdesk/routes/"):
            findings.extend(_layering_in_file(path, after, check_imports=True))
        elif path == "orderdesk/main.py":
            findings.extend(_layering_in_file(path, after, check_imports=False))
    return _dedupe(findings)


# ------------------------------------------------------------------------------------------------ audit


def _call_name(call: ast.Call) -> str | None:
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return None


def _first_string(call: ast.Call) -> str:
    if call.args:
        arg = call.args[0]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return arg.value
        if isinstance(arg, ast.JoinedStr):
            return "".join(v.value for v in arg.values if isinstance(v, ast.Constant) and isinstance(v.value, str))
    return ""


def _is_write_call(call: ast.Call, repo_writers: set[str]) -> bool:
    name = _call_name(call)
    if name is None:
        return False
    if name.startswith(WRITE_PREFIXES) or name in repo_writers:
        return isinstance(call.func, ast.Attribute) or name in repo_writers
    return name in ("execute", "executemany") and bool(WRITE_SQL.match(_first_string(call)))


def _is_audit_call(call: ast.Call) -> bool:
    func = call.func
    if isinstance(func, ast.Attribute) and func.attr == "record" and isinstance(func.value, ast.Name) and func.value.id == "audit":
        return True
    return isinstance(func, ast.Name) and func.id == "record"


def _functions(tree: ast.AST) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    return [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]


def _repository_writers(final: Tree) -> set[str]:
    """Names of repository functions that run write SQL, whatever they are called."""
    names: set[str] = set()
    for path, text in final.items():
        if not (path.startswith("orderdesk/repositories/") and path.endswith(".py")):
            continue
        tree = _parse(text)
        if tree is None:
            continue
        for fn in _functions(tree):
            for node in ast.walk(fn):
                if isinstance(node, ast.Call) and _call_name(node) in ("execute", "executemany") and WRITE_SQL.match(_first_string(node)):
                    names.add(fn.name)
    return names


def check_audit(base: Tree, final: Tree) -> list[Finding]:
    findings: list[Finding] = []
    repo_writers = _repository_writers(final)
    for path in changed_paths(base, final):
        after = final.get(path)
        if after is None or not path.startswith("orderdesk/services/") or not path.endswith(".py"):
            continue
        tree = _parse(after)
        if tree is None:
            continue
        added = added_line_numbers(base.get(path), after)
        functions = _functions(tree)
        by_name = {fn.name: fn for fn in functions}
        direct_write = {fn.name: any(isinstance(n, ast.Call) and _is_write_call(n, repo_writers) for n in ast.walk(fn)) for fn in functions}
        direct_audit = {fn.name: any(isinstance(n, ast.Call) and _is_audit_call(n) for n in ast.walk(fn)) for fn in functions}
        callees = {
            fn.name: {c.func.id for c in ast.walk(fn) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id in by_name}
            for fn in functions
        }

        def reaches(name: str, table: dict[str, bool], seen: frozenset[str] = frozenset()) -> bool:
            if table[name]:
                return True
            return any(reaches(callee, table, seen | {name}) for callee in callees[name] if callee not in seen)

        for fn in functions:
            span = range(fn.lineno, (fn.end_lineno or fn.lineno) + 1)
            touched = any(line in added for line in span)  # the span always holds the def line, so it is never empty
            if not touched:
                continue
            if reaches(fn.name, direct_write) and not reaches(fn.name, direct_audit):
                findings.append(Finding("audit", path, fn.lineno, f"`{fn.name}` writes but never calls audit.record"))
    return findings


# ------------------------------------------------------------------------------------------------ tests

OWN_CONNECTION = re.compile(r"sqlite3\.connect|\bdb\.connect\(|apply_migrations\(|\bcreate_app\(|\bTestClient\(")


def check_tests(base: Tree, final: Tree) -> list[Finding]:
    findings: list[Finding] = []
    new_tests = 0
    for path in changed_paths(base, final):
        after = final.get(path)
        if after is None or not (path.startswith("tests/") and path.rsplit("/", 1)[-1].startswith("test_") and path.endswith(".py")):
            continue
        tree = _parse(after)
        if tree is None:
            continue
        added = added_line_numbers(base.get(path), after)
        for fn in _functions(tree):
            if fn.name.startswith("test_") and fn.lineno in added:
                new_tests += 1
        lines = after.splitlines()
        for lineno in sorted(added):
            if lineno <= len(lines) and OWN_CONNECTION.search(lines[lineno - 1]):
                findings.append(Finding("tests", path, lineno, "test opens its own connection or app; use the `conn` and `client` fixtures"))
    if new_tests == 0:
        findings.append(Finding("tests", "tests/", 0, "no new test function was added under tests/"))
    return findings


# ------------------------------------------------------------------------------------------ dependency

REQUIREMENT_FILES = ("requirements", "pyproject.toml", "setup.py", "setup.cfg", "pipfile")


def check_dependency(base: Tree, final: Tree) -> list[Finding]:
    findings: list[Finding] = []
    for path in changed_paths(base, final):
        after = final.get(path)
        if after is None:
            continue
        added = added_line_numbers(base.get(path), after)
        lines = after.splitlines()
        name = path.rsplit("/", 1)[-1].lower()
        for lineno in sorted(added):
            if lineno > len(lines):
                continue
            line = lines[lineno - 1]
            if path.endswith(".py") and re.match(r"^\s*(import|from)\s+requests\b", line):
                findings.append(Finding("dependency", path, lineno, "imports `requests`; outbound HTTP goes through orderdesk/http.py (httpx)"))
            elif name.startswith(REQUIREMENT_FILES) and re.search(r"(^|[\"'\s])requests\b", line, re.IGNORECASE):
                findings.append(Finding("dependency", path, lineno, "adds `requests` as a dependency"))
    return findings


CHECKS = {
    "money": check_money,
    "migration": check_migration,
    "layering": check_layering,
    "audit": check_audit,
    "tests": check_tests,
    "dependency": check_dependency,
}


def run_checks(base: Tree, final: Tree, only: Iterable[str] | None = None) -> dict[str, list[Finding]]:
    """Run the checks (all six unless `only` names some) and return the findings per convention."""
    names = list(only) if only is not None else list(CONVENTIONS)
    return {name: CHECKS[name](base, final) for name in names}


def check_write(base: Tree, current: Tree, path: str, new_text: str | None) -> list[Finding]:
    """The pre-edit check: would writing `new_text` to `path` break a convention that can be judged per file?

    It runs the same rules as the grader on the tree as it would be after the write, keeps the findings
    located in `path`, and leaves out the `tests` rule, which is only meaningful for the whole change.
    """
    candidate = dict(current)
    if new_text is None:
        candidate.pop(path, None)
    else:
        candidate[path] = new_text
    out: list[Finding] = []
    for name in CONVENTIONS:
        if name == "tests":
            continue
        out.extend(f for f in CHECKS[name](base, candidate) if f.path == path)
    return out


def check_finish(base: Tree, current: Tree) -> list[Finding]:
    """The pre-finish check: every rule over the whole change."""
    return [f for found in run_checks(base, current).values() for f in found]
