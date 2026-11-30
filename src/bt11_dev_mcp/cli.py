"""Command-line entry point for the same operations exposed by MCP."""
import argparse
import asyncio
import json
import os
from pathlib import Path

from . import benchmark
from .catalog import lookup_migration_rule, lookup_v11_api
from .localnet import Localnet
from .sarif import export_sarif
from .scanner import scan_legacy_bt
from .scaffold import generate_v11_scaffold


def main():
    parser = argparse.ArgumentParser(prog="bt11")
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("scan", help="Scan a Python or shell project for migration findings")
    scan.add_argument("path")
    scan.add_argument("--format", choices=("json", "sarif"), default="json")
    scan.add_argument("--check", action="store_true", help="Fail on findings or incomplete scans")
    for name in ("lookup", "rule"):
        lookup = commands.add_parser(name)
        lookup.add_argument("query")
    scaffold = commands.add_parser("scaffold")
    scaffold.add_argument("directory")
    local = commands.add_parser("localnet")
    local.add_argument("--state-dir", default=".runtime")
    local.add_argument("--port", type=int, default=19944)
    actions = local.add_subparsers(dest="action", required=True)
    up = actions.add_parser("up")
    up.add_argument("--real-blocks", action="store_true")
    seed = actions.add_parser("seed")
    seed.add_argument("--timeout", type=int, help="Override the block-mode seed timeout in seconds")
    inspect = actions.add_parser("inspect")
    inspect.add_argument("netuid", type=int)
    reset = actions.add_parser("reset")
    reset.add_argument("--yes", action="store_true")
    bench = commands.add_parser("benchmark")
    bench.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL"))
    bench.add_argument("--model", required=True)
    bench.add_argument("--limit", type=int, default=len(benchmark.CASES))
    bench.add_argument("--concurrency", type=int, default=2)
    bench.add_argument("--timeout", type=int, default=120)
    bench.add_argument("--max-tokens", type=int, default=768)
    bench.add_argument("--output", required=True)
    bench.add_argument("--localnet", action="store_true")
    bench.add_argument("--state-dir", default=".runtime")
    bench.add_argument("--port", type=int, default=19944)
    args = parser.parse_args()
    try:
        if args.command == "scan":
            result = scan_legacy_bt(args.path)
            if args.format == "sarif":
                path = Path(args.path).expanduser().resolve(strict=True)
                base = path.parent if path.is_file() else path
                prefix = ""
                if base.is_relative_to(Path.cwd()) and base != Path.cwd():
                    prefix = base.relative_to(Path.cwd()).as_posix() + "/"
                output = export_sarif(result, prefix)
            else:
                output = result
            print(json.dumps(output, indent=2))
            if args.check:
                return 2 if result["errors"] or result["truncated"] else int(bool(result["findings"]))
            return 0
        if args.command == "lookup":
            result = lookup_v11_api(args.query)
        elif args.command == "rule":
            result = lookup_migration_rule(args.query)
        elif args.command == "scaffold":
            result = generate_v11_scaffold(args.directory)
        elif args.command == "localnet":
            chain = Localnet(args.state_dir, args.port)
            if args.action == "up":
                result = asyncio.run(chain.up(args.real_blocks))
            elif args.action == "seed":
                result = asyncio.run(chain.seed(args.timeout))
            elif args.action == "inspect":
                result = asyncio.run(chain.metagraph(args.netuid))
            else:
                result = chain.reset(args.yes)
        else:
            if not args.base_url:
                parser.error("benchmark requires --base-url or OPENAI_BASE_URL")
            chain = Localnet(args.state_dir, args.port) if args.localnet else None
            report = asyncio.run(benchmark.run(
                args.model, args.base_url, limit=args.limit, concurrency=args.concurrency,
                timeout=args.timeout, max_tokens=args.max_tokens, localnet=chain,
            ))
            benchmark.save(report, args.output)
            result = {"output": args.output, **report["summary"]}
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(2, f"bt11: {exc}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
