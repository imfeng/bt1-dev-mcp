"""Static dependency and command checks. Never execute the scanned project."""
import json
import re
import shlex
import tomllib
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from packaging.version import InvalidVersion, Version

from .catalog import RULES

PACKAGE = r"bittensor(?:[_.-](?:cli|wallet))?"
TOKEN = re.compile(rf"(?<![\w./-])({PACKAGE})(?:\[[^\]]+\])?(?![\w.-])", re.I)
SPEC = re.compile(r"\s*[~!<>=^]*\s*\d[\w.*+-]*(?:\s*,\s*[!<>=~]+\s*[\w.*+-]+)*")
INSTALL = re.compile(r"(?:^|\s)(?:pip\d*(?:\.\d+)?\s+install|uv\s+add)\s+", re.I)
COMMAND = re.compile(r"""(?<![\w.-])btcli(?=\s|['"\x60]|$)""")


def file_kind(path: Path):
    name = path.name.lower()
    if name == "dockerfile" or name.startswith("dockerfile.") or name.endswith(".dockerfile"):
        return "docker"
    if name == "pyproject.toml":
        return "project"
    if (name.startswith("requirements") or path.parent.name == "requirements") and name.endswith((".txt", ".in")):
        return "requirements"
    if name == "readme" or name.endswith((".md", ".rst", ".txt", ".mdx")) and name.startswith("readme."):
        return "readme"
    return None


def old_version(spec):
    spec = spec.strip()
    if not spec:
        return False
    if spec.startswith(("^", "~")) and not spec.startswith("~="):
        return Version(spec[1:]).major < 11
    if spec[0].isdigit():
        return Version(spec.removesuffix(".*")).major < 11
    for item in Requirement("bittensor" + spec).specifier:
        if item.operator in {"==", "===", "~=", "<", "<="}:
            bound = Version(item.version.removesuffix(".*"))
            if bound.major < 11 or (item.operator == "<" and bound == Version("11")):
                return True
    return False


def dependency(name, spec):
    package = name.lower().replace("_", "-").replace(".", "-")
    if package == "bittensor":
        try:
            if not old_version(spec):
                return
        except (InvalidRequirement, InvalidVersion):
            return
    return package


def project_dependencies(data):
    project = data.get("project", {})
    groups = [project.get("dependencies", [])]
    groups.extend(project.get("optional-dependencies", {}).values())
    groups.extend(data.get("dependency-groups", {}).values())
    for group in groups:
        for entry in group:
            if not isinstance(entry, str):
                continue
            try:
                req = Requirement(entry)
            except InvalidRequirement:
                continue
            if re.fullmatch(PACKAGE, req.name, re.I):
                yield req.name, str(req.specifier), entry
    poetry = data.get("tool", {}).get("poetry", {})
    tables = [poetry.get("dependencies", {}), poetry.get("dev-dependencies", {})]
    tables.extend(g.get("dependencies", {}) for g in poetry.get("group", {}).values())
    for table in tables:
        for name, spec in table.items():
            if re.fullmatch(PACKAGE, name, re.I):
                version = spec.get("version", "") if isinstance(spec, dict) else spec
                if isinstance(version, str):
                    yield name, version, None


def project_hits(code):
    lines = code.splitlines()
    used = set()
    for name, spec, entry in project_dependencies(tomllib.loads(code)):
        package = dependency(name, spec)
        if not package:
            continue
        for line, raw in enumerate(lines, 1):
            if raw.lstrip().startswith("#"):
                continue
            if entry is not None:
                # Match complete dependency literals, once per occurrence. Descriptions
                # and other project metadata can contain the very same example.
                if re.match(r"^\s*(?:description|name|readme)\s*=", raw):
                    continue
                literal = re.compile(rf"""(['"])({re.escape(entry)})\1""")
                offset = next((m.start(2) for m in literal.finditer(raw)
                               if (line, m.start(2)) not in used), -1)
            else:
                match = re.match(rf"""^\s*['"]?({re.escape(name)})['"]?\s*=""", raw)
                offset = match.start(1) if match and spec in raw else -1
            if offset >= 0 and (line, offset) not in used:
                used.add((line, offset))
                yield line, raw, offset, "dependency", package
                break


def text_hits(kind, code, cli_rules):
    if kind == "project":
        yield from project_hits(code)
        return
    installing = in_cli = False
    for number, raw in enumerate(code.splitlines(), 1):
        text = raw.rstrip()
        if kind != "readme":
            text = re.split(r"(?:^|\s)#", text, 1)[0].rstrip()
        continued = text.endswith("\\")
        text = text.removesuffix("\\")
        if kind in {"requirements", "docker"}:
            install = INSTALL.search(text)
            # Docker's exec form preserves argument boundaries as a JSON array.
            if kind == "docker" and re.match(r"^\s*RUN\s+\[", text, re.I):
                try:
                    argv = json.loads(text[text.index("["):])
                except ValueError:
                    argv = []
                if isinstance(argv, list) and all(isinstance(arg, str) for arg in argv):
                    if INSTALL.search(" ".join(argv)):
                        install = re.search(r'"(?:install|add)"\s*,', text)
            if kind == "requirements" or installing or install:
                start = install.end() if install else 0
                for match in TOKEN.finditer(text, start):
                    if kind == "requirements" and text[:match.start()].strip():
                        continue
                    spec = SPEC.match(text, match.end())
                    package = dependency(match[1], spec[0] if spec else "")
                    if package:
                        yield number, raw, match.start(), "dependency", package
            installing = continued and (installing or bool(install))
        if kind == "requirements":
            continue
        command = COMMAND.search(text)
        if not command and not in_cli:
            continue
        start = command.start() if command else 0
        try:
            if kind == "docker" and "[" in text[:start]:
                args = json.loads(text[text.index("["):])
                if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
                    continue
            else:
                tokens = shlex.split(text[start:].replace("\x60", " "), comments=True)
                args = tokens if command else ["btcli", *tokens]
        except ValueError:
            in_cli = False
            continue
        for rule_kind, flag in cli_rules(args):
            offset = text.find(flag, start)
            if offset >= 0:
                yield number, raw, offset, rule_kind, flag
        in_cli = continued and "--" not in args


def scan_text(kind, code, cli_rules):
    seen = set()
    try:
        for line, raw, offset, category, name in text_hits(kind, code, cli_rules):
            key = (line, offset, category, name)
            if key not in seen:
                seen.add(key)
                yield {**RULES[category, name], "line": line, "confidence": "high",
                       "column_utf8": len(raw[:offset].encode()) + 1}
    except (AttributeError, TypeError, tomllib.TOMLDecodeError) as exc:
        raise ValueError("Invalid dependency manifest") from exc
