"""SDK 11.3.12 counterpart to legacy_subnet.py, with a read-only intent preview."""
import bittensor as bt


class MigratedValidator:
    def __init__(self, endpoint, wallet):
        self.wallet = wallet
        self.sub = bt.Subtensor(network=endpoint)

    def tick(self, netuid, uids, weights):
        graph = self.sub.subnets.metagraph(netuid)
        intent = bt.SetWeights(netuid=netuid, uids=uids, weights=weights)
        return graph, self.sub.plan(intent, self.wallet)


async def balance(endpoint, address):
    async with bt.Subtensor(network=endpoint) as sub:
        return await sub.balances.get(address)
