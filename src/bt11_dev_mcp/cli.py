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
from .summary import summary
from .scanner import scan_legacy_bt
from .scaffold import generate_v11_scaffold


def main():
    parser = argparse.ArgumentParser(prog="bt11", description="Check Bittensor migrations and run a disposable local subnet.")
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("scan", help="Check source, dependencies and documented commands")
    scan.add_argument("path", help="File or directory with Python, shell, README, requirements, pyproject.toml or Dockerfile inputs")
    scan.add_argument("--format", choices=("text", "json", "sarif"), default="text", help="Grouped summary (default), full JSON or SARIF")
    scan.add_argument("--check", action="store_true", help="Exit 1 on any finding (including review) or 2 on incomplete scans")
    for name, description in (("lookup", "Look up a pinned SDK operation or signature"),
                              ("rule", "Explain a migration rule ID or search by name")):
        lookup = commands.add_parser(name, help=description, description=description)
        lookup.add_argument("query", help="Operation name or rule ID, e.g. SetWeights or write:set_weights")
    scaffold = commands.add_parser("scaffold", help="Create a sample miner, validator, weights preview and tests")
    scaffold.add_argument("directory", help="New directory to create under an existing parent")
    local = commands.add_parser("localnet", help="Manage a disposable official Docker node")
    local.add_argument("--state-dir", default=".runtime", help="Fixture state directory (default .runtime)")
    local.add_argument("--port", type=int, default=19944, help="Loopback RPC port (default 19944)")
    actions = local.add_subparsers(dest="action", required=True)
    up = actions.add_parser("up", help="Start the local Docker node and check RPC")
    up.add_argument("--real-blocks", action="store_true", help="Use normal block timing instead of fast blocks")
    seed = actions.add_parser("seed", help="Fund disposable wallets and register local roles")
    seed.add_argument("--timeout", type=int, help="Override the block-mode seed timeout in seconds")
    inspect = actions.add_parser("inspect", help="Show registered neurons and permits")
    inspect.add_argument("netuid", type=int, help="Subnet number from seed")
    weights = actions.add_parser("weights", help="Submit and verify one local validator row")
    weights.add_argument("--yes", action="store_true", help="Sign with the seeded local validator")
    weights.add_argument("--timeout", default=180, type=int, help="Wait for planning and final read-back in seconds")
    reset = actions.add_parser("reset", help="Discard the managed node and network")
    reset.add_argument("--yes", action="store_true", help="Confirm deletion of the local chain")
    bench = commands.add_parser("benchmark", help="Compare paired expression tasks on a model endpoint")
    bench.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL"), help="OpenAI-compatible base ending in /v1")
    bench.add_argument("--model", required=True, help="Backend model ID")
    bench.add_argument("--limit", type=int, default=len(benchmark.CASES), help="Number of paired cases")
    bench.add_argument("--concurrency", type=int, default=2, help="Maximum parallel requests")
    bench.add_argument("--timeout", type=int, default=120, help="Request timeout in seconds")
    bench.add_argument("--max-tokens", type=int, default=768, help="Maximum tokens per answer")
    bench.add_argument("--output", required=True, help="New output JSON file")
    bench.add_argument("--localnet", action="store_true", help="Check reference reads on a seeded fixture")
    bench.add_argument("--state-dir", default=".runtime", help="Fixture state directory (default .runtime)")
    bench.add_argument("--port", type=int, default=19944, help="Loopback RPC port (default 19944)")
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
            print(summary(result, args.path) if args.format == "text" else json.dumps(output, indent=2))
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
            elif args.action == "weights":
                result = asyncio.run(chain.weights(args.yes, args.timeout))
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
