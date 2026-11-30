"""Generate a compact, runnable subnet example around the pinned SDK."""
import shutil
from pathlib import Path

from .catalog import SDK

FILES = {
    "requirements.txt": f"bittensor=={SDK}\npytest>=8,<10\n",
    "miner.py": '''"""Serve a deterministic example workload over localhost HTTP."""
import argparse
import asyncio
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

import bittensor as bt


def solve(challenge: int) -> int:
    return challenge ** 2


async def registered_uid(client, netuid, hotkey):
    """Accepts a real Subtensor client or a compatible injected client."""
    return await client.neurons.uid(hotkey_ss58=hotkey, netuid=netuid)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            challenge = int(self.path.removeprefix("/solve/"))
            if not self.path.startswith("/solve/") or abs(challenge) > 1_000_000:
                raise ValueError
        except ValueError:
            self.send_error(400, "Expected /solve/<integer>, magnitude at most one million")
            return
        body = json.dumps({"answer": solve(challenge)}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


async def check(endpoint, netuid, hotkey):
    async with bt.Subtensor(endpoint) as client:
        uid = await registered_uid(client, netuid, hotkey)
    if uid is None:
        raise SystemExit("Miner hotkey has no UID on this subnet.")
    print(f"Registered miner UID {uid}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", default="ws://127.0.0.1:19944")
    parser.add_argument("--netuid", required=True, type=int)
    parser.add_argument("--hotkey", required=True)
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    asyncio.run(check(args.endpoint, args.netuid, args.hotkey))
    if not args.check_only:
        HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
''',
    "validator.py": '''"""Discover a miner UID and score a response from the local example."""
import argparse
import asyncio
import json
from urllib.request import urlopen

import bittensor as bt


def score(challenge: int, answer: int) -> float:
    return float(type(answer) is int and answer == challenge * challenge)


async def miner_uid(client, netuid, hotkey):
    graph = await client.subnets.metagraph(netuid=netuid, commitments=False)
    neuron = graph.by_hotkey(hotkey) if graph is not None else None
    return neuron.uid if neuron is not None else None


async def validate(endpoint, netuid, hotkey, port, challenge):
    async with bt.Subtensor(endpoint) as client:
        uid = await miner_uid(client, netuid, hotkey)
    if uid is None:
        raise SystemExit("Miner not found in metagraph.")
    with urlopen(f"http://127.0.0.1:{port}/solve/{challenge}", timeout=3) as response:
        answer = json.loads(response.read(4096))["answer"]
    return {"uid": uid, "score": score(challenge, answer)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", default="ws://127.0.0.1:19944")
    parser.add_argument("--netuid", required=True, type=int)
    parser.add_argument("--miner-hotkey", required=True)
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--challenge", type=int, default=17)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(validate(
        args.endpoint, args.netuid, args.miner_hotkey, args.port, args.challenge))))
''',
    "intent.py": '''"""Build a typed weights intent and preview it without signing."""
import argparse
import asyncio

import bittensor as bt
from bittensor.wallet import Wallet


def weight_intent(netuid, uid, version_key=0):
    return bt.SetWeights(netuid=netuid, uids=[uid], weights=[1.0],
                         version_key=version_key)


async def preview(endpoint, netuid, uid, wallet_path, version_key, wait_seconds=60):
    wallet = Wallet(name="validator", hotkey="default", path=wallet_path)
    intent = weight_intent(netuid, uid, version_key)
    clock = asyncio.get_running_loop().time
    deadline = clock() + wait_seconds
    async with bt.Subtensor(endpoint) as client:
        while True:
            try:
                return await client.plan(intent, wallet)
            except bt.ChainError as error:
                if error.code != bt.ErrorCode.RATE_LIMITED or clock() >= deadline:
                    raise
                await asyncio.sleep(min(2, deadline - clock()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", default="ws://127.0.0.1:19944")
    parser.add_argument("--netuid", required=True, type=int)
    parser.add_argument("--uid", required=True, type=int)
    parser.add_argument("--wallet-path", required=True)
    parser.add_argument("--version-key", type=int, default=0)
    parser.add_argument("--wait-seconds", type=int, default=60)
    args = parser.parse_args()
    print(asyncio.run(preview(args.endpoint, args.netuid, args.uid,
                              args.wallet_path, args.version_key, args.wait_seconds)))
''',
    "test_subnet.py": '''from intent import weight_intent
from miner import solve
from validator import score


def test_scores_work_and_rejects_bad_answers():
    assert score(17, solve(17)) == 1.0
    assert score(17, 0) == 0.0
    assert score(1, True) == 0.0


def test_weights_intent():
    intent = weight_intent(2, 7)
    assert intent.netuid == 2 and intent.uids == [7] and intent.weights == [1.0]
''',
    "README.md": '''# Local subnet example

Install requirements and run `python -m pytest`. Use the netuid, miner hotkey,
miner UID and wallet path from `bt11 localnet seed` in the commands below.

```sh
python miner.py --netuid NETUID --hotkey MINER_HOTKEY
python validator.py --netuid NETUID --miner-hotkey MINER_HOTKEY
python intent.py --netuid NETUID --uid MINER_UID --wallet-path WALLET_PATH
```

The first command checks on-chain registration and serves a small localhost HTTP
workload. The second finds the miner in the metagraph and checks its answer.
The last previews a SetWeights intent. Validator permits and emission are
runtime concerns. A successful preview is evidence about planning only.

SDK v11 provides chain calls. This example owns its HTTP transport and scoring.
The chain helpers accept an injected compatible client for unit tests.
''',
}


def generate_v11_scaffold(directory: str) -> dict:
    """Create an example in a new directory without overwriting files."""
    target = Path(directory).expanduser().absolute()
    target.mkdir()
    written = []
    try:
        for name, content in FILES.items():
            (target / name).write_text(content, encoding="utf-8")
            written.append(name)
    except OSError:
        shutil.rmtree(target)
        raise
    return {"sdk_version": SDK, "directory": str(target), "files": written}
