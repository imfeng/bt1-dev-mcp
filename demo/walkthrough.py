"""Walk through an actual SDK migration and a disposable localnet."""
import argparse
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

from bittensor.wallet import Wallet
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from bt11_dev_mcp.localnet import IMAGE, Localnet
from bt11_dev_mcp.scaffold import generate_v11_scaffold
from bt11_dev_mcp.scanner import scan_legacy_bt

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache" / "demo"
EVIDENCE = ROOT / "evidence" / "omlx-2026-12-16-sdk-11.3.12.json"


def heading(title, number):
    print(f"\033[1;36mbt11-dev-mcp   /   {number:02d}   {title.upper()}\033[0m", flush=True)
    print()


async def show_mcp():
    heading("Scan and look up the pinned API", 2)
    params = StdioServerParameters(command=sys.executable, args=["-m", "bt11_dev_mcp.server"])
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()

            async def call(tool, args):
                reply = await session.call_tool(tool, args)
                if reply.isError:
                    raise RuntimeError(reply.content[0].text)
                return json.loads(reply.content[0].text)

            print("MCP > scan_legacy_bt", flush=True)
            scan = await call("scan_legacy_bt", {"path": str(ROOT / "examples/legacy_subnet.py")})
            for row in scan["findings"]:
                print(f"  {row['path']}:{row['line']:<2}  {row['id']}")
            print("\nMCP > lookup_migration_rule   write:set_weights", flush=True)
            rule = await call("lookup_migration_rule", {"query": "write:set_weights"})
            # FastMCP can emit each list item as its own content block.
            if isinstance(rule, list):
                rule = rule[0]
            print(f"  {rule['operation']}  /  SDK {rule['sdk_version']}")
            print("\nMCP > lookup_v11_api   SetWeights", flush=True)
            api = await call("lookup_v11_api", {"query": "SetWeights"})
            entry = api["matches"][0]
            print("  bt.SetWeights(netuid=..., uids=[...], weights=[...])")
            assert {"netuid", "uids", "weights"} <= entry["input_schema"]["properties"].keys()
            print("  " + entry["docs_url"], flush=True)


def port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def command(args, cwd):
    done = subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True,
                          text=True, timeout=90)
    if done.returncode:
        raise RuntimeError(done.stderr or done.stdout)
    return done.stdout


async def exercise(chain, project, network, scoring):
    def log(stream, text):
        print(text, file=stream, flush=True)

    log(network, "$ bt11 localnet up")
    ready = await chain.up()
    log(network, f"  {IMAGE}\n  RPC ready / fast blocks: {ready['fast_blocks']}\n")
    log(network, "  image " + ready["image_id"])
    log(network, "$ bt11 localnet seed")
    seed = await chain.seed()
    uid = seed["netuid"]
    log(network, f"  subnet {uid} activated")
    validator_role = seed["roles"]["validator"]
    log(network, f"  validator stake (rao) {validator_role['stake_rao']} / permit {validator_role['validator_permit']}")
    for role, row in seed["roles"].items():
        log(network, f"  registered {role:<9} UID {row['uid']}")
    log(network, f"\n$ bt11 localnet inspect {uid}")
    graph = await chain.metagraph(uid)
    uids = [row["uid"] for row in graph["neurons"]]
    log(network, f"  metagraph block {graph['block']}  /  UIDs {uids}")
    assert set(uids) == {row["uid"] for row in seed["roles"].values()}

    before = scan_legacy_bt(str(ROOT / "examples/legacy_subnet.py"))
    after = scan_legacy_bt(str(ROOT / "examples/migrated_subnet.py"))
    assert before["findings"] and not after["findings"] and not after["errors"]
    log(scoring, f"Migration scan   legacy {len(before['findings'])} findings / v11 {len(after['findings'])}")
    scaffold = generate_v11_scaffold(str(project))
    log(scoring, "$ bt11 scaffold ./subnet")
    log(scoring, f"  SDK {scaffold['sdk_version']} / {len(scaffold['files'])} files\n")
    miner = seed["roles"]["miner"]
    app_port = str(port())
    endpoint = ["--endpoint", chain.endpoint, "--netuid", str(uid)]
    miner_args = ["miner.py", *endpoint, "--hotkey", miner["hotkey"], "--port", app_port]
    log(scoring, "$ python miner.py --netuid NETUID --hotkey MINER_HOTKEY")
    with subprocess.Popen([sys.executable, *miner_args], cwd=project,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as process:
        try:
            deadline = time.monotonic() + 10
            while True:
                try:
                    with socket.create_connection(("127.0.0.1", int(app_port)), timeout=0.5):
                        break
                except OSError:
                    if process.poll() is not None or time.monotonic() > deadline:
                        raise
                    time.sleep(0.1)
            log(scoring, "  " + process.stdout.readline().strip())
            log(scoring, "\n$ python validator.py --netuid NETUID --miner-hotkey MINER_HOTKEY")
            result = command(["validator.py", *endpoint, "--miner-hotkey", miner["hotkey"],
                              "--port", app_port], project).strip()
            assert json.loads(result) == {"uid": miner["uid"], "score": 1.0}
            log(scoring, "  " + result)
        finally:
            process.terminate()
    log(scoring, "\n$ python intent.py --netuid NETUID --uid MINER_UID --wallet-path WALLET_PATH")
    preview = command(["intent.py", *endpoint, "--uid", str(miner["uid"]),
                       "--wallet-path", seed["wallet_path"]], project)
    assert "set_weights" in preview
    log(scoring, "  SetWeights preview returned / no signature requested")
    spec = importlib.util.spec_from_file_location("migrated_subnet", ROOT / "examples/migrated_subnet.py")
    migrated = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migrated)
    wallet = Wallet(name="validator", hotkey="default", path=seed["wallet_path"])
    validator = migrated.MigratedValidator(chain.endpoint, wallet)
    try:
        migrated_graph, plan = await asyncio.to_thread(validator.tick, uid, [miner["uid"]], [1.0])
        assert migrated_graph.by_hotkey(miner["hotkey"]).uid == miner["uid"]
        assert plan.op == "set_weights"
    finally:
        validator.sub.close()
    log(scoring, "  Migrated v10 example also passed metagraph and preview checks")
    log(scoring, "\n$ bt11 localnet weights --yes")
    proof = await chain.weights(confirm=True)
    assert proof["sent"] == proof["read_back"] == {str(miner["uid"]): 1.0}
    log(scoring, "  " + json.dumps(proof, sort_keys=True))
    log(scoring, "\n$ python -m pytest -q")
    log(scoring, "  " + command(["-m", "pytest", "-q"], project).splitlines()[-1])


def verify(record=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="walk-", dir=CACHE) as workspace:
        workspace = Path(workspace)
        chain = Localnet(workspace / "chain", port())
        try:
            if record:
                with (CACHE / "network.txt").open("w") as network, (CACHE / "scoring.txt").open("w") as scoring:
                    asyncio.run(exercise(chain, workspace / "subnet", network, scoring))
            else:
                asyncio.run(exercise(chain, workspace / "subnet", sys.stdout, sys.stdout))
        finally:
            chain.reset(confirm=True)


def show_benchmark():
    heading("Paired local-model benchmark", 5)
    data = json.loads(EVIDENCE.read_text())
    print(f"{data['model']}   /   {data['sdk_version']}   /   rubric v{data['scorer_version']}")
    print(f"Same model and {data['summary']['baseline']['cases']} versioned tasks per arm")
    print()
    print(f"{'Measure':<34}{'Task only':>12}{'MCP lookups':>15}")
    for label, key, total in (
        ("Compiles as Python", "compiled", "cases"),
        ("Pinned API contract", "contract_pass", "cases"),
        ("Localnet-backed contract", "localnet_contract_pass", "localnet_cases"),
    ):
        columns = [f"{arm[key]}/{arm[total]}" for arm in data["summary"].values()]
        print(f"{label:<34}{columns[0]:>12}{columns[1]:>15}")
    print()
    print("Try it from this checkout:")
    print("  uvx --from git+https://github.com/imfeng/bt1-dev-mcp.git bt11 scan examples/legacy_subnet.py")
    print("  python demo/walkthrough.py verify")
    print(f"\nEvidence: {EVIDENCE.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scene", choices=("legacy", "mcp", "network", "scoring", "benchmark", "verify", "record"))
    scene = parser.parse_args().scene
    if scene == "legacy":
        heading("A v10 validator before migration", 1)
        for i, line in enumerate((ROOT / "examples/legacy_subnet.py").read_text().splitlines(), 1):
            color = "\033[1;33m" if i in {9, 12, 13, 18, 19} else ""
            print(f"{i:2d}  {color}{line}\033[0m")
    elif scene == "mcp":
        asyncio.run(show_mcp())
    elif scene in {"network", "scoring"}:
        heading("Official Docker localnet" if scene == "network" else "Run the migrated subnet workflow",
                3 if scene == "network" else 4)
        print("Captured from a live fixture · waits condensed\n")
        print((CACHE / f"{scene}.txt").read_text(), end="")
    elif scene == "benchmark":
        show_benchmark()
    else:
        verify(record=scene == "record")


if __name__ == "__main__":
    main()
