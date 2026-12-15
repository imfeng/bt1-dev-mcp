"""Find supported v9/v10 patterns without importing a scanned project."""
import ast
import os
import shlex
from pathlib import Path

from .catalog import RULES, SDK
from .manifests import file_kind, scan_text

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


CLIENT = "$subtensor"
INFERRED = "$inferred"
GRAPH = "$metagraph"


def _client_name(name):
    return name == "subtensor" or name.endswith("_subtensor") or name == "async_subtensor"


def _sdk_client(path):
    return path.startswith("bittensor.") and path.rsplit(".", 1)[-1] in SDK_CLIENTS


class ClassIndex:
    """Keep class summaries only. Resolve bases by import path, never by a bare suffix."""

    def __init__(self):
        self.classes = {}
        self.resolved = {}

    def fields(self, name, seen=()):
        if name in self.resolved:
            return self.resolved[name]
        if name not in self.classes or name in seen or len(seen) >= 64:
            return {}
        bases, own = self.classes[name]
        fields = {}
        for base in reversed(bases):
            fields.update(self.fields(base, (*seen, name)))
        fields.update(own)
        self.resolved[name] = fields
        return fields


class Scanner(ast.NodeVisitor):
    def __init__(self, filename="module.py", index=None, collecting=False):
        self.bindings = {}
        self.fields = None
        self.discovered = None
        self.hits = {}
        self.index = index or ClassIndex()
        self.collecting = collecting
        parts = list(Path(filename).with_suffix("").parts)
        if parts[0] == "src" and len(parts) > 1:
            parts.pop(0)
        self.package = parts[:-1]
        self.module = ".".join(self.package if parts[-1] == "__init__" else parts)
        self.logged = False

    def hit(self, node, kind, name, inferred=False):
        if self.collecting:
            return
        rule = RULES.get((kind, name))
        if not rule:
            return
        if (kind, name) == ("symbol", "logging"):
            if self.logged:
                return
            self.logged = True
        self.hits[node.lineno, node.col_offset, kind, name] = {
            **rule, "line": node.lineno, "column_utf8": node.col_offset + 1,
            "confidence": "low" if inferred else "high",
        }

    def qualified(self, node):
        if isinstance(node, ast.Name):
            return self.bindings.get(node.id) or ""
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id == "self":
                if self.fields is not None and node.attr in self.fields:
                    return self.fields[node.attr] or ""
                return INFERRED if _client_name(node.attr) else ""
            prefix = self.qualified(node.value)
            if _client_name(node.attr) and not prefix.startswith("bittensor"):
                return INFERRED
            return f"{prefix}.{node.attr}" if prefix else ""
        return ""

    def value(self, node):
        if isinstance(node, ast.Await):
            return self.value(node.value)
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
            options = [self.value(part) for part in node.values]
            if CLIENT in options:
                return CLIENT if all(v in (CLIENT, INFERRED) for v in options) else INFERRED
        if isinstance(node, ast.Call):
            path = self.qualified(node.func)
            if _sdk_client(path):
                return CLIENT
            if path in ("bittensor.metagraph", "bittensor.Metagraph", CLIENT + ".metagraph",
                        CLIENT + ".subnets.metagraph"):
                return GRAPH
            if path.rsplit(".", 1)[-1] in ("get_subtensor", "initialize_subtensor"):
                return INFERRED
            if isinstance(node.func, ast.Name) and node.func.id in (
                    "get_subtensor", "initialize_subtensor", "MockSubtensor"):
                return INFERRED
        return self.qualified(node)

    def bind(self, target, value):
        if isinstance(target, ast.Name):
            self.bindings[target.id] = value
        elif (self.fields is not None and isinstance(target, ast.Attribute)
              and isinstance(target.value, ast.Name) and target.value.id == "self"):
            self.fields[target.attr] = value
            if self.discovered is not None and value in (CLIENT, GRAPH, INFERRED):
                self.discovered[target.attr] = value
        elif isinstance(target, (ast.Tuple, ast.List)):
            for item in target.elts:
                self.bind(item, None)

    def visit_Import(self, node):
        for alias in node.names:
            name = alias.asname or alias.name.split(".")[0]
            self.bindings[name] = alias.name if alias.asname else name
            if alias.name.startswith("bittensor.") and alias.name not in ("bittensor.wallet", "bittensor.metagraph"):
                self.hit(node, "symbol", alias.name.rsplit(".", 1)[-1])

    def visit_ImportFrom(self, node):
        prefix = node.module or ""
        if node.level:
            keep = len(self.package) - node.level + 1
            prefix = ".".join(filter(None, (*self.package[:max(keep, 0)], prefix)))
        if prefix == "bittensor.utils.weight_utils":
            self.hit(node, "symbol", "weight_utils")
        for alias in node.names:
            self.bindings[alias.asname or alias.name] = f"{prefix}.{alias.name}"
            if prefix == "bittensor" or prefix.startswith("bittensor."):
                self.hit(node, "symbol", alias.name)

    def visit_Assign(self, node):
        self.visit(node.value)
        value = self.value(node.value)
        for target in node.targets:
            self.bind(target, value)
            if (self.discovered is not None and isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name) and target.value.id == "self"
                    and not value and not (isinstance(node.value, ast.Constant) and node.value.value is None)):
                self.discovered.pop(target.attr, None)

    def visit_AnnAssign(self, node):
        self.visit(node.annotation)
        if node.value:
            self.visit(node.value)
        self.bind(node.target, self.annotation(node.annotation) or self.value(node.value))

    def annotation(self, node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            try:
                node = ast.parse(node.value, mode="eval").body
            except (SyntaxError, ValueError):
                return None
        if isinstance(node, ast.Subscript) and ast.unparse(node.value).split(".")[-1] in (
                "Optional", "Union", "Annotated"):
            args = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
            if ast.unparse(node.value).split(".")[-1] == "Annotated":
                args = args[:1]
            return next((v for arg in args if (v := self.annotation(arg))), None)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            return self.annotation(node.left) or self.annotation(node.right)
        if _sdk_client(self.qualified(node)):
            return CLIENT
        if isinstance(node, ast.Name) and node.id in SDK_CLIENTS and node.id not in self.bindings:
            return INFERRED
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if (node.value.id in ("bt", "bittensor") and node.value.id not in self.bindings
                    and node.attr in SDK_CLIENTS):
                return INFERRED
        return None

    def visit_With(self, node):
        for item in node.items:
            self.visit(item.context_expr)
            if item.optional_vars:
                self.bind(item.optional_vars, self.value(item.context_expr))
        for statement in node.body:
            self.visit(statement)

    visit_AsyncWith = visit_With

    def visit_For(self, node):
        self.visit(node.iter)
        self.bind(node.target, None)
        for statement in node.body + node.orelse:
            self.visit(statement)

    visit_AsyncFor = visit_For

    def visit_comprehension_scope(self, node):
        saved = self.bindings.copy()
        for generator in node.generators:
            self.visit(generator.iter)
            self.bind(generator.target, None)
            for condition in generator.ifs:
                self.visit(condition)
        if isinstance(node, ast.DictComp):
            self.visit(node.key)
            self.visit(node.value)
        else:
            self.visit(node.elt)
        self.bindings = saved

    visit_ListComp = visit_SetComp = visit_DictComp = visit_GeneratorExp = visit_comprehension_scope

    def visit_FunctionDef(self, node):
        saved = self.bindings.copy()
        fields = self.fields
        if fields is not None and node.name != "__init__":
            self.fields = fields.copy()
        for default in (*node.args.defaults, *node.args.kw_defaults):
            if default:
                self.visit(default)
        for item in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs,
                     node.args.vararg, node.args.kwarg):
            if item:
                if item.annotation:
                    self.visit(item.annotation)
                value = self.annotation(item.annotation)
                if not item.annotation and _client_name(item.arg):
                    value = INFERRED
                self.bindings[item.arg] = value
        for statement in node.body:
            self.visit(statement)
        self.fields = fields
        self.bindings = saved
        self.bindings[node.name] = None

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        saved, outer, previous = self.bindings.copy(), self.fields, self.discovered
        self.discovered = {} if self.collecting else None
        name = f"{self.module}.{node.name}"
        bases = []
        for base in node.bases:
            self.visit(base)
            path = self.qualified(base)
            if not path and isinstance(base, ast.Name):
                path = f"{self.module}.{base.id}"
            bases.append(path)
        known = self.index.fields(name) if not self.collecting else {}
        self.fields = known.copy()
        for statement in node.body:
            if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
                self.fields[statement.target.id] = self.annotation(statement.annotation) or self.value(statement.value)
            elif isinstance(statement, ast.Assign):
                for target in statement.targets:
                    if isinstance(target, ast.Name):
                        self.fields[target.id] = self.value(statement.value)
        for statement in sorted(node.body, key=lambda s: getattr(s, "name", None) != "__init__"):
            self.visit(statement)
            # Optional clients often get reset to None in an exception branch.
            if getattr(statement, "name", "") == "__init__":
                for attr, value in known.items():
                    if value and not self.fields.get(attr):
                        self.fields[attr] = value
        if self.collecting:
            self.index.classes[name] = (bases, {**self.fields, **self.discovered})
        self.fields, self.bindings, self.discovered = outer, saved, previous
        self.bindings[node.name] = name

    def visit_Attribute(self, node):
        path = self.qualified(node)
        if path.startswith("bittensor.") and node.attr not in ("wallet", "metagraph", "subtensor"):
            self.hit(node, "symbol", node.attr)
        self.generic_visit(node)

    def visit_Call(self, node):
        path = self.qualified(node.func)
        if path in ("bittensor.wallet", "bittensor.metagraph"):
            self.hit(node.func, "symbol", path.split(".")[-1])
        if _sdk_client(path) or path in ("bittensor.wallet", "bittensor.Wallet"):
            for kwarg in node.keywords:
                self.hit(kwarg, "constructor", kwarg.arg)
        if isinstance(node.func, ast.Attribute):
            receiver = self.value(node.func.value)
            method = node.func.attr
            if receiver == GRAPH:
                self.hit(node.func, "graph", method)
            if receiver in (CLIENT, INFERRED):
                for kind in ("read", "write"):
                    self.hit(node.func, kind, method, receiver == INFERRED)
                if ("write", method) in RULES or method in {"execute", "plan", "submit_shielded"}:
                    for kwarg in node.keywords:
                        self.hit(kwarg, "shield", kwarg.arg, receiver == INFERRED)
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
                    findings.append({**RULES["cli", flag], "line": lineno, "confidence": "high",
                                     "column_utf8": len(text[:text.index(flag)].encode()) + 1})
        else:
            yield from findings
        segments = []


def scan_legacy_bt(path: str, max_files: int = 5000, max_findings: int = 2000) -> dict:
    """Check source, dependencies and documented commands without executing them."""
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
                if not candidate.is_symlink() and (
                        candidate.suffix in {".py", ".sh", ".bash", ".zsh"} or file_kind(candidate)):
                    yield candidate

    findings, errors = [], []
    count = 0
    truncated = False

    def walk_error(error):
        errors.append({"path": str(error.filename), "error": str(error.strerror)})

    def parse(file, relative):
        import tokenize
        if not file.is_file() or file.stat().st_size > 2_000_000:
            raise ValueError("Skipped non-regular or oversized file")
        with tokenize.open(file) as handle:
            return ast.parse(handle.read(), filename=relative)

    # Summarize the bounded file set first, so traversal order cannot hide a base class.
    # Reparse for findings instead of retaining every project's AST in memory.
    from itertools import islice
    selected = list(islice(files(), max_files + 1))
    truncated = len(selected) > max_files
    index = ClassIndex()
    for file in selected[:max_files]:
        if file.suffix == ".py":
            relative = file.name if root.is_file() else file.relative_to(root).as_posix()
            try:
                Scanner(relative, index, collecting=True).visit(parse(file, relative))
            except (OSError, UnicodeError, SyntaxError, ValueError, RecursionError):
                continue  # The reporting pass records the per-file error.

    for file in selected[:max_files]:
        relative = file.name if root.is_file() else file.relative_to(root).as_posix()
        count += 1
        try:
            if not file.is_file() or file.stat().st_size > 2_000_000:
                raise ValueError("Skipped non-regular or oversized file")
            if file.suffix == ".py":
                tree = parse(file, relative)
                scanner = Scanner(relative, index)
                scanner.visit(tree)
                hits = list(scanner.hits.values())
                # An import and a use on the same line still have distinct columns.
            elif file.suffix in {".sh", ".bash", ".zsh"}:
                hits = list(_shell_findings(file.read_text(encoding="utf-8")))
            elif kind := file_kind(file):
                hits = list(scan_text(kind, file.read_text(encoding="utf-8"), cli_rules))
            else:
                raise ValueError("Expected Python, shell, requirements, pyproject.toml, Dockerfile or README")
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
