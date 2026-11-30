import asyncio
import importlib.util

import bittensor as bt
import pytest

from bt11_dev_mcp.scaffold import FILES


def test_generated_miner_can_use_simnet():
    simnet = pytest.importorskip("simnet")
    spec = importlib.util.spec_from_loader("generated_miner", loader=None)
    miner = importlib.util.module_from_spec(spec)
    exec(compile(FILES["miner.py"], "miner.py", "exec"), miner.__dict__)
    chain = simnet.Chain()
    owner = chain.account("Example owner", tao=2000)
    account = chain.account("Example miner", tao=100)

    async def check():
        async with bt.Subtensor(network=simnet.NETWORK, substrate=chain) as client:
            created = (await client.execute(
                bt.RegisterSubnet(hotkey_ss58=owner.hotkey_ss58), owner,
            )).raise_for_failure()
            netuid = created.data["netuid"]
            chain.advance(10)
            (await client.execute(bt.StartCall(netuid=netuid), owner)).raise_for_failure()
            assert await miner.registered_uid(client, netuid, account.hotkey_ss58) is None
            (await client.execute(bt.BurnedRegister(
                netuid=netuid, hotkey_ss58=account.hotkey_ss58,
            ), account)).raise_for_failure()
            assert await miner.registered_uid(client, netuid, account.hotkey_ss58) == 1

    asyncio.run(check())
