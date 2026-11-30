"""Find supported v9/v10 patterns without importing a scanned project."""
import ast
import os
import shlex
from pathlib import Path

from .catalog import RULES, SDK

SKIP = {".git", ".venv", "venv", "node_modules", "__pycache__", ".runtime", ".cache", "build", "dist"}
SDK_CLIENTS = {"Subtensor", "AsyncSubtensor", "MockSubtensor", "get_async_subtensor", "subtensor"}


def cli_rules(argv: list[str]):
    if not argv or Path(argv[0]).name != "btcli":
        return
    past_options = False
    for token in argv[1:]:
        if token == "--":
            past_options = True
        if not past_options and ("cli", flag := token.split("=", 1)[0]) in RULES:
            yield "cli", flag


class Scanner(ast.NodeVisitor):
    def __init__(self):
        self.bindings: dict[str, str | None] = {}
        self.instance_clients: set[str] | None = None
        self.hits: dict[tuple[int, int, str, str], dict] = {}

    def hit(self, node, kind, name):
        rule = RULES.get((kind, name))
        if rule:
            self.hits[node.lineno, node.col_offset, kind, name] = {
                **rule, "line": node.lineno, "column_utf8": node.col_offset + 1,
            }

    def qualified(self, node):
        if isinstance(node, ast.Name):
            return self.bindings.get(node.id) or ""
        if isinstance(node, ast.Attribute):
            if (self.instance_clients is not None and isinstance(node.value, ast.Name)
                    and node.value.id == "self" and node.attr in self.instance_clients):
                return "$subtensor"
            prefix = self.qualified(node.value)
            return f"{prefix}.{node.attr}" if prefix else ""
        return ""

    def value(self, node):
        if isinstance(node, ast.Await):
            return self.value(node.value)
        if isinstance(node, ast.Call):
            path = self.qualified(node.func)
            if path.startswith("bittensor.") and path.rsplit(".", 1)[-1] in SDK_CLIENTS:
                return "$subtensor"
        return self.qualified(node)

    def bind(self, target, value):
        if isinstance(target, ast.Name):
            self.bindings[target.id] = value
        elif (self.instance_clients is not None and isinstance(target, ast.Attribute)
              and isinstance(target.value, ast.Name) and target.value.id == "self"):
            if value == "$subtensor":
                self.instance_clients.add(target.attr)
            else:
                self.instance_clients.discard(target.attr)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for item in target.elts:
                self.bind(item, None)

    def visit_Import(self, node):
        for alias in node.names:
            name = alias.asname or alias.name.split(".")[0]
            self.bindings[name] = alias.name if alias.asname else name
            if alias.name.startswith("bittensor."):
                self.hit(node, "symbol", alias.name.rsplit(".", 1)[-1])

    def visit_ImportFrom(self, node):
        for alias in node.names:
            prefix = node.module if node.level == 0 else None
            self.bindings[alias.asname or alias.name] = f"{prefix}.{alias.name}" if prefix else None
            if prefix and (prefix == "bittensor" or prefix.startswith("bittensor.")):
                self.hit(node, "symbol", alias.name)

    def visit_Assign(self, node):
        self.visit(node.value)
        for target in node.targets:
            self.bind(target, self.value(node.value))

    def visit_AnnAssign(self, node):
        self.visit(node.annotation)
        if node.value:
            self.visit(node.value)
        self.bind(node.target, self.value(node.value) or self.client_annotation(node.annotation))

    def client_annotation(self, node):
        path = self.qualified(node)
        if path.startswith("bittensor.") and path.rsplit(".", 1)[-1] in SDK_CLIENTS:
            return "$subtensor"
        return None

    def visit_With(self, node):
        for item in node.items:
            self.visit(item.context_expr)
            if item.optional_vars:
                self.bind(item.optional_vars, self.value(item.context_expr))
        for statement in node.body:
            self.visit(statement)

    visit_AsyncWith = visit_With

    def visit_FunctionDef(self, node):
        saved = self.bindings.copy()
        for item in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs,
                     node.args.vararg, node.args.kwarg):
            if item:
                if item.annotation:
                    self.visit(item.annotation)
                self.bindings[item.arg] = self.client_annotation(item.annotation)
        for statement in node.body:
            self.visit(statement)
        self.bindings = saved
        self.bindings[node.name] = None

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        saved = self.bindings.copy()
        outer_clients = self.instance_clients
        self.instance_clients = set()
        # Establish constructor instance attributes before scanning sibling methods.
        body = sorted(node.body, key=lambda stmt: getattr(stmt, "name", None) != "__init__")
        for statement in body:
            self.visit(statement)
        self.instance_clients = outer_clients
        self.bindings = saved
        self.bindings[node.name] = None

    def visit_Attribute(self, node):
        path = self.qualified(node)
        if path.startswith("bittensor."):
            self.hit(node, "symbol", node.attr)
        self.generic_visit(node)

    def visit_Call(self, node):
        path = self.qualified(node.func)
        if path.startswith("bittensor.") and path.rsplit(".", 1)[-1] in SDK_CLIENTS:
            for kwarg in node.keywords:
                self.hit(kwarg, "constructor", kwarg.arg)
        if isinstance(node.func, ast.Attribute) and self.qualified(node.func.value) == "$subtensor":
            method = node.func.attr
            for kind in ("read", "write"):
                self.hit(node.func, kind, method)
            if ("write", method) in RULES or method in {"execute", "plan", "submit_shielded"}:
                for kwarg in node.keywords:
                    self.hit(kwarg, "shield", kwarg.arg)
        if path in {"subprocess.run", "subprocess.Popen", "subprocess.check_call",
                    "subprocess.check_output", "subprocess.call", "os.system"}:
            argument = node.args[0] if node.args else next(
                (kw.value for kw in node.keywords if kw.arg == "args"), None
            )
            try:
                value = ast.literal_eval(argument)
                argv = shlex.split(value) if isinstance(value, str) else value
                if isinstance(argv, (tuple, list)) and all(isinstance(t, str) for t in argv):
                    for kind, name in cli_rules(argv):
                        self.hit(argument, kind, name)
            except (ValueError, TypeError, SyntaxError):
                pass
        self.generic_visit(node)


def _shell_findings(code):
    segments = []
    for line, raw in enumerate(code.splitlines(), 1):
        prefix = raw.rstrip()
        segments.append((line, prefix.removesuffix("\\")))
        if prefix.endswith("\\"):
            continue
        argv = []
        findings = []
        for lineno, text in segments:
            try:
                tokens = shlex.split(text, comments=True)
            except ValueError:
                break
            if not argv and tokens and Path(tokens[0]).name != "btcli":
                break
            argv.extend(tokens)
            flags = set(cli_rules(argv))
            for token in tokens:
                flag = token.split("=", 1)[0]
                if ("cli", flag) in flags:
                    findings.append({**RULES["cli", flag], "line": lineno,
                                     "column_utf8": len(text[:text.index(flag)].encode()) + 1})
        else:
            yield from findings
        segments = []


def scan_legacy_bt(path: str, max_files: int = 5000, max_findings: int = 2000) -> dict:
    """Scan Python and straightforward shell scripts, reporting incomplete coverage."""
    if not 1 <= max_files <= 50_000 or not 1 <= max_findings <= 20_000:
        raise ValueError("Invalid scan limits")
    root = Path(path).expanduser().resolve(strict=True)
    if not root.is_file() and not root.is_dir():
        raise ValueError("Expected a regular file or directory")

    def files():
        if root.is_file():
            yield root
            return
        for folder, dirs, names in os.walk(root, followlinks=False, onerror=walk_error):
            dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith("."))
            for name in sorted(names):
                candidate = Path(folder, name)
                if not candidate.is_symlink() and candidate.suffix in {".py", ".sh", ".bash", ".zsh"}:
                    yield candidate

    findings, errors = [], []
    count = 0
    truncated = False

    def walk_error(error):
        errors.append({"path": str(error.filename), "error": str(error.strerror)})

    for file in files():
        if count == max_files:
            truncated = True
            break
        relative = file.name if root.is_file() else file.relative_to(root).as_posix()
        count += 1
        try:
            if not file.is_file() or file.stat().st_size > 2_000_000:
                raise ValueError("Skipped non-regular or oversized file")
            if file.suffix == ".py":
                import tokenize
                with tokenize.open(file) as handle:
                    tree = ast.parse(handle.read(), filename=relative)
                scanner = Scanner()
                scanner.visit(tree)
                hits = list(scanner.hits.values())
                # An import and a use on the same line still have distinct columns.
            elif file.suffix in {".sh", ".bash", ".zsh"}:
                hits = list(_shell_findings(file.read_text(encoding="utf-8")))
            else:
                raise ValueError("Expected a Python or shell file")
        except (OSError, UnicodeError, SyntaxError, ValueError, RecursionError) as error:
            errors.append({"path": relative, "error": str(error)})
            continue
        remaining = max_findings - len(findings)
        hits.sort(key=lambda h: (h["line"], h["column_utf8"], h["id"]))
        findings.extend({"path": relative, **hit} for hit in hits[:remaining])
        if len(hits) > remaining:
            truncated = True
            break
    return {"sdk_version": SDK, "files": count, "findings": findings,
            "errors": errors, "truncated": truncated}
