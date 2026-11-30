"""Intentional SDK v10 fixture for the migration scanner demo."""
import bittensor as bt
from bittensor import AsyncSubtensor as OldAsync


class LegacyValidator:
    def __init__(self, config, wallet):
        self.wallet = wallet
        self.sub = bt.Subtensor(config=config)

    def tick(self, netuid, uids, weights):
        graph = self.sub.metagraph(netuid)
        self.sub.set_weights(self.wallet, netuid, uids, weights)
        return graph


async def balance(address):
    async with OldAsync(network="local") as sub:
        return await sub.get_balance(address)
