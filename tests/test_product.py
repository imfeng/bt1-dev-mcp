import asyncio
import json
import os
import socket
import subprocess
import sys
import time

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from bt11_dev_mcp.benchmark import grade, live_checks
from bt11_dev_mcp.cases import CASES
from bt11_dev_mcp.localnet import Localnet
from bt11_dev_mcp.scaffold import generate_v11_scaffold


def command(*args, cwd):
    result = subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True,
                            text=True, timeout=85)
    assert result.returncode == 0, result.stderr
    return result


def port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def test_scaffold_runs_its_own_tests(tmp_path):
    target = tmp_path / "subnet"
    result = generate_v11_scaffold(str(target))
    assert result["sdk_version"] == "11.3.12"
    with pytest.raises(FileExistsError):
        generate_v11_scaffold(str(target))
    assert "2 passed" in command("-m", "pytest", "-q", cwd=target).stdout


def test_mcp_stdio_and_write_boundary(tmp_path):
    (tmp_path / "legacy.py").write_text("import bittensor as bt\nbt.AsyncSubtensor()\n")

    async def verify():
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "bt11_dev_mcp.server"],
            env={"BT11_WORKSPACE": str(tmp_path)},
        )
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                tools = {tool.name for tool in (await session.list_tools()).tools}
                assert tools == {"lookup_migration_rule", "lookup_v11_api", "scan_legacy_bt",
                                 "generate_v11_scaffold", "localnet_up", "localnet_seed_subnet",
                                 "localnet_inspect_metagraph", "localnet_reset"}
                result = await session.call_tool("lookup_v11_api", {"query": "AddStake"})
                assert not result.isError
                assert json.loads(result.content[0].text)["sdk_version"] == "11.3.12"
                result = await session.call_tool("scan_legacy_bt", {"path": "legacy.py"})
                assert not result.isError
                findings = json.loads(result.content[0].text)["findings"]
                assert [hit["id"] for hit in findings] == ["symbol:AsyncSubtensor"]
                result = await session.call_tool("generate_v11_scaffold", {"directory": "../escape"})
                assert result.isError
                result = await session.call_tool("generate_v11_scaffold", {"directory": "subnet"})
                assert not result.isError
                result = await session.call_tool("localnet_up")
                assert result.isError
    asyncio.run(verify())
    assert (tmp_path / "subnet/miner.py").is_file()


def test_benchmark_ast_contract():
    for case in CASES:
        assert case.answers
        for answer in case.answers:
            assert grade(case, answer) == {"compiles": True, "contract_pass": True}
    case = next(case for case in CASES if case.id == "transfer")
    assert grade(case, "bt.Transfer(amount_tao=amount_tao, dest_ss58=dest_ss58)")["contract_pass"]
    assert not grade(case, "bt.Transfer(dest_ss58=dest_ss58, amount_alpha=amount_tao)")["contract_pass"]
    assert not grade(case, "import os\n0")["compiles"]
    assert not grade(case, "(__import__('os').system('false'), 0)")["contract_pass"]


def test_root_register_default_hotkey_equivalents():
    case = next(case for case in CASES if case.id == "root_register")
    assert grade(case, "bt.RootRegister(hotkey_ss58=wallet.hotkey.ss58_address)")["contract_pass"]
    assert grade(case, "bt.RootRegister(hotkey_ss58=None)")["contract_pass"]
    assert not grade(case, "bt.RootRegister(hotkey_ss58=wallet.coldkey.ss58_address)")["contract_pass"]


def test_require_reset_confirmation(tmp_path):
    with pytest.raises(ValueError, match="explicit"):
        Localnet(tmp_path).reset()
    with pytest.raises(ValueError, match="explicit"):
        asyncio.run(Localnet(tmp_path).weights())


@pytest.mark.localnet
@pytest.mark.skipif(os.getenv("BT11_RUN_LOCALNET") != "1", reason="opt in to Docker integration")
def test_real_localnet_and_generated_subnet(tmp_path):
    chain = Localnet(tmp_path / "run", port())
    target = tmp_path / "subnet"
    generate_v11_scaffold(str(target))
    try:
        assert asyncio.run(chain.up())["fast_blocks"] is True
        seeded = asyncio.run(chain.seed())
        assert asyncio.run(chain.seed()) == seeded
        assert seeded["roles"]["validator"]["validator_permit"]
        assert seeded["roles"]["validator"]["stake_rao"] > 0
        assert all(asyncio.run(live_checks(chain)).values())
        graph = asyncio.run(chain.metagraph(seeded["netuid"]))
        assert {row["uid"] for row in graph["neurons"]} == {0, 1, 2}
        netuid = str(seeded["netuid"])
        miner = seeded["roles"]["miner"]
        app_port = str(port())
        endpoint = ["--endpoint", chain.endpoint, "--netuid", netuid]
        with subprocess.Popen(
            [sys.executable, "miner.py", *endpoint, "--hotkey", miner["hotkey"],
             "--port", app_port], cwd=target, stdout=subprocess.PIPE, text=True,
        ) as process:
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
                scored = command("validator.py", *endpoint, "--miner-hotkey", miner["hotkey"],
                                 "--port", app_port, cwd=target)
                assert '"score": 1.0' in scored.stdout
                intent = command("intent.py", *endpoint, "--uid", str(miner["uid"]),
                                 "--wallet-path", seeded["wallet_path"], cwd=target)
                assert "set_weights" in intent.stdout
            finally:
                process.terminate()
        proof = asyncio.run(chain.weights(confirm=True))
        assert proof["sent"] == proof["read_back"] == {str(miner["uid"]): 1.0}
        assert proof["validator_uid"] == seeded["roles"]["validator"]["uid"]
        assert proof["finalized_block"] > 0 and proof["extrinsic_id"]
        assert asyncio.run(chain.weights(confirm=True)) == proof
        steps = next(chain.directory.glob("*/steps.jsonl")).read_text().splitlines()
        assert [json.loads(s)["step"] for s in steps].count("set weights") == 1
    finally:
        chain.reset(confirm=True)


@pytest.mark.localnet
@pytest.mark.skipif(os.getenv("BT11_RUN_LOCALNET") != "1", reason="opt in to Docker integration")
def test_real_block_mode(tmp_path):
    from bt11_dev_mcp.localnet import LocalnetError

    chain = Localnet(tmp_path / "real", port())
    try:
        assert asyncio.run(chain.up(real_blocks=True))["fast_blocks"] is False
        with pytest.raises(LocalnetError, match="switching block modes"):
            asyncio.run(chain.up(real_blocks=False))
    finally:
        assert chain.reset(confirm=True)["removed"]
