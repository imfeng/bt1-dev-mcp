"""Offline catalog backed by the installed, pinned SDK."""
import inspect
from functools import cache
from importlib.metadata import version

import bittensor as bt
from bittensor.executor import Executor

SDK = "11.3.12"
MIGRATION = "https://www.bittensor.com/docs/migration"
PYPI = f"https://pypi.org/project/bittensor/{SDK}/"

# Kind, legacy spelling, new SDK operation, replacement guidance.
_RULES = [
    ("symbol", "metagraph", "metagraph", "Use client.subnets.metagraph(netuid=...) and iterate neuron records."),
    ("symbol", "wallet", None, "bt.wallet remains an alias. Prefer bt.Wallet with explicit name, hotkey and path, without config."),
    ("symbol", "axon", "ServeAxon", "Own the HTTP service and use ServeAxon to advertise it."),
    ("symbol", "dendrite", None, "Replace the removed transport with application HTTP calls."),
    ("symbol", "weight_utils", "SetWeights", "Remove legacy weight conversion imports. Check normalization and units before passing weights to SetWeights."),
    ("symbol", "add_args", None, "Define your own argument parser and pass explicit SDK arguments."),
    ("symbol", "AsyncSubtensor", "Subtensor", "Use async with bt.Subtensor(network) as client."),
    ("symbol", "MockSubtensor", "Subtensor", "Use a local node or inject a compatible substrate into bt.Subtensor."),
    ("symbol", "get_async_subtensor", "Subtensor", "Use async with bt.Subtensor(network) as client."),
    ("symbol", "Metagraph", "metagraph", "Fetch through client.subnets.metagraph(netuid=...)."),
    ("symbol", "Config", None, "Own script configuration with a parser and pass explicit constructor arguments."),
    ("symbol", "Axon", "ServeAxon", "Implement neuron transport in your app. Use ServeAxon for chain advertisement."),
    ("symbol", "Dendrite", None, "Implement or migrate neuron transport separately from chain registration."),
    ("symbol", "Synapse", None, "Define the application request and response schema in your transport layer."),
    ("symbol", "logging", None, "Use standard library logging.getLogger('bittensor')."),
    ("symbol", "NeuronInfo", "neurons", "Use typed neuron reads or metagraph neuron records."),
    ("constructor", "config", "Subtensor", "Pass explicit constructor arguments instead of config. Set network on the client and name, hotkey and path on a wallet."),
    ("constructor", "mock", "Subtensor", "Use localnet or the supported substrate injection point."),
    ("read", "get_hotkey_owner", "hotkey_owner", "Use client.read('hotkey_owner', hotkey_ss58=...)."),
    ("read", "get_stake_for_coldkey", "stake_for_coldkey", "Use client.read('stake_for_coldkey', coldkey_ss58=...) and inspect stake positions."),
    ("read", "is_hotkey_registered", "uid", "Test client.neurons.uid(hotkey_ss58=..., netuid=...) is not None. UID zero is valid."),
    ("read", "get_commitment", "commitment", "Resolve the UID to a hotkey, then client.read('commitment', netuid=..., hotkey_ss58=...). Check for None."),
    ("write", "set_commitment", "Commitments.set_commitment", "Review encoding and signing for bt.calls.Commitments.set_commitment(netuid, info). This builds a call only."),
    ("read", "neurons", "neurons", "Use client.neurons.all(netuid, lite=False) for full neuron records."),
    ("read", "subnet", "subnet", "Use client.subnets.info(netuid) and check the available fields."),
    ("read", "subnet_exists", "subnets", "Check netuid membership in client.subnets.all()."),
    ("read", "tempo", "subnet", "Use client.subnets.info(netuid).tempo."),
    ("read", "blocks_since_last_update", "blocks_since_last_update", "Use client.read('blocks_since_last_update', netuid=..., uid=...)."),
    ("read", "min_allowed_weights", "min_allowed_weights", "Use client.read('min_allowed_weights', netuid=...)."),
    ("read", "max_weight_limit", "max_weight_limit", "Use client.read('max_weight_limit', netuid=...). Check units before normalization."),
    ("read", "query_subtensor", "Subtensor.query", "Pass a storage descriptor and parameters to client.query instead of a storage name."),
    ("read", "get_block_hash", "block_info", "Read client.block_info(block).hash after checking for a missing block."),
    ("graph", "sync", "metagraph", "Refetch client.subnets.metagraph(netuid=...) instead of mutating the previous graph."),
    ("read", "get_balance", "balance", "client.balances.get(address)"),
    ("read", "get_balances", "balances", "client.balances.get_many(addresses)"),
    ("read", "get_existential_deposit", "existential_deposit", "client.balances.existential_deposit()"),
    ("read", "get_stake", "stake", "client.staking.get(coldkey_ss58, hotkey_ss58, netuid)"),
    ("read", "get_stake_info_for_coldkey", "stake_for_coldkey", "client.staking.stake_for_coldkey(coldkey_ss58=...)"),
    ("read", "get_stake_info_for_coldkeys", "stake_for_coldkeys", "client.staking.stake_for_coldkeys(coldkey_ss58s=...)"),
    ("read", "all_subnets", "subnets", "client.subnets.all()"),
    ("read", "get_all_subnets_info", "subnets", "client.subnets.all()"),
    ("read", "get_subnet_info", "subnet", "client.subnets.info(netuid=...)"),
    ("read", "get_subnet_burn_cost", "subnet_registration_cost", "client.subnets.subnet_registration_cost()"),
    ("read", "get_current_block", "Subtensor.block", "Use client.block in sync code or await client.block() in async code."),
    ("read", "recycle", "burn", "client.subnets.burn(netuid=...)"),
    ("read", "get_subnet_price", "alpha_price", "client.prices.alpha_price(netuid=...)"),
    ("read", "get_subnet_prices", "alpha_prices", "client.prices.alpha_prices()"),
    ("read", "get_subnet_hyperparameters", "subnet_hyperparameters", "client.subnets.subnet_hyperparameters(netuid=...)"),
    ("read", "get_uid_for_hotkey_on_subnet", "uid", "client.neurons.uid(hotkey_ss58=..., netuid=...)"),
    ("read", "metagraph", "metagraph", "Use client.subnets.metagraph(netuid=...) for typed per-neuron records. client.read returns a wire-shaped dictionary."),
    ("read", "neurons_lite", "neurons", "client.read('neurons', netuid=..., lite=True)"),
    ("read", "get_delegate_take", "delegate_take", "client.read('delegate_take', hotkey_ss58=...)"),
    ("read", "weights", "weights", "client.weights.weights(netuid=...). Values are normalized proportions."),
    ("read", "bonds", "bonds", "client.weights.bonds(netuid=...). Values are normalized proportions."),
    ("write", "transfer", "Transfer", "Plan and execute bt.Transfer(dest_ss58=..., amount_tao=...). For transfer_all=True use bt.TransferAll(dest_ss58=...)."),
    ("write", "add_stake", "AddStake", "Plan and execute bt.AddStake(netuid=..., hotkey_ss58=..., amount_tao=...). For safe_staking use AddStakeLimit with limit_price_rao and allow_partial."),
    ("write", "unstake", "RemoveStake", "Plan and execute bt.RemoveStake(netuid=..., hotkey_ss58=..., amount_alpha=...). For safe_unstaking use RemoveStakeLimit."),
    ("write", "move_stake", "MoveStake", "Plan and execute bt.MoveStake(...)."),
    ("write", "swap_stake", "SwapStake", "Plan and execute bt.SwapStake(...)."),
    ("write", "transfer_stake", "TransferStake", "Plan and execute bt.TransferStake(...)."),
    ("write", "unstake_all", "UnstakeAll", "Plan and execute bt.UnstakeAll(hotkey_ss58=...)."),
    ("write", "set_auto_stake", "SetAutoStake", "Plan and execute bt.SetAutoStake(netuid=..., hotkey_ss58=...)."),
    ("write", "register", "BurnedRegister", "Use the capped BurnedRegister intent for paid registration. Review PowRegister for intentional proof-of-work."),
    ("write", "burned_register", "BurnedRegister", "Plan and execute bt.BurnedRegister(netuid=...). Use max_burn_tao to set an explicit cap. The SDK uses register_limit and requires Shield."),
    ("write", "register_subnet", "RegisterSubnet", "Plan and execute bt.RegisterSubnet(); get the assigned netuid from result.data."),
    ("write", "root_register", "RootRegister", "Plan and execute bt.RootRegister()."),
    ("write", "start_call", "StartCall", "Plan and execute bt.StartCall(netuid=...)."),
    ("write", "serve_axon", "ServeAxon", "Plan and execute bt.ServeAxon(netuid=..., ip=..., port=...)."),
    ("write", "set_weights", "SetWeights", "Use parallel uids and weights lists, or weights={uid: weight} with uids omitted. Check version_key and let the intent select plain vs timelocked submission."),
    ("write", "commit_weights", "CommitWeightHash", "For legacy salt commits use CommitWeightHash. Review protocol before migrating to CommitWeights."),
    ("write", "reveal_weights", "RevealWeights", "Use RevealWeights for legacy salt commits. Timelocked commits follow their own reveal flow."),
    ("write", "set_delegate_take", "SetTake", "Plan and execute bt.SetTake(take=...). Float means a fraction, integer means raw u16."),
    ("write", "set_subnet_identity", "SetSubnetIdentity", "Plan and execute bt.SetSubnetIdentity(netuid=..., subnet_name=..., ...). Pass the identity fields directly."),
    ("write", "set_children", "SetChildren", "Plan and execute bt.SetChildren(netuid=..., children=...). Float shares are 0–1."),
    ("shield", "mev_protection", "Subtensor.execute", "Review the pinned executor's shielded keyword and per-intent behavior. Preserve explicit shielding where required."),
    ("shield", "mev_shield", "Subtensor.execute", "Use the pinned executor's shielded keyword in Python. Review requirements before changing behavior."),
    ("write", "mev_submit_encrypted", "Subtensor.submit_shielded", "Use client.submit_shielded(intent, wallet) for explicit shielding."),
    ("dependency", "bittensor", None, "This constraint targets a pre-v11 SDK. Check compatibility before updating the pin."),
    ("dependency", "bittensor-cli", None, "The v11 bittensor distribution includes btcli. Review the separate CLI dependency."),
    ("dependency", "bittensor-wallet", None, "Migrate wallet imports to bittensor.wallet and remove the separate package when compatible."),
    ("cli", "--wallet.name", None, "Prefer --wallet or -w across commands. The root CLI also accepts --wallet.name."),
    ("cli", "--wallet.hotkey", None, "Use --wallet-hotkey or -H."),
    ("cli", "--wallet.path", None, "Use --wallet-path."),
    ("cli", "--subtensor.network", None, "Use --network or -n."),
    ("cli", "--subtensor.chain_endpoint", None, "Pass the websocket URL as --network."),
    ("cli", "--no-prompt", None, "Prefer --yes or -y. --no-prompt is also accepted as a compatibility alias."),
    ("cli", "--json-output", None, "Use --json."),
    ("cli", "--mev-protection", None, "Use --mev-shield. Review the intent's shielding requirements."),
    ("cli", "--no-mev-protection", None, "Review safety before opting out. The new CLI flag is --no-mev-shield."),
]

RULES = {
    (kind, name): {
        "id": f"{kind}:{name}", "legacy": name, "operation": operation,
        "guidance": guidance, "source": MIGRATION, "sdk_version": SDK,
    }
    for kind, name, operation, guidance in _RULES
}


def lookup_migration_rule(query: str) -> list[dict]:
    """Find exact rule IDs or case-insensitive substrings."""
    for rule in RULES.values():
        if rule["id"] == query.strip():
            return [rule.copy()]
    needle = query.strip().casefold()
    exact = [rule.copy() for rule in RULES.values() if rule["id"].casefold() == needle]
    return exact or [rule.copy() for rule in RULES.values() if needle in rule["id"].casefold()]


@cache
def _catalog() -> dict[str, dict]:
    if version("bittensor") != SDK:
        raise RuntimeError(f"Install bittensor=={SDK} to use this catalog.")
    entries = {}
    for read in bt.reads.list_reads():
        entries[read["name"]] = {**read, "kind": "read", "python": f"client.read('{read['name']}', ...)"}
    for intent in bt.intents.list_tools():
        cls = bt.intents.REGISTRY[intent["name"]]
        entries[cls.__name__] = {
            **intent, "kind": "intent", "python": f"bt.{cls.__name__}{inspect.signature(cls)}",
        }
    for name, target in {
        "Subtensor": bt.Subtensor, "Subtensor.block": bt.client.Client.block,
        "Subtensor.query": bt.client.Client.query,
        "Commitments.set_commitment": bt.calls.Commitments.set_commitment,
        "Subtensor.plan": Executor.plan, "Subtensor.execute": Executor.execute,
        "Subtensor.submit_shielded": Executor.submit_shielded, "Policy": bt.Policy,
    }.items():
        entries[name] = {
            "name": name, "kind": "client", "python": f"{name}{inspect.signature(target)}",
            "summary": (inspect.getdoc(target) or "").split("\n\n")[0],
            "docs_url": PYPI,
        }
    return entries


def lookup_v11_api(query: str, limit: int = 8) -> dict:
    """Return installed wheel signatures, schemas and official documentation."""
    if not 1 <= limit <= 30:
        raise ValueError("limit must be between 1 and 30")
    needle = query.strip().replace("-", "_").casefold()
    entries = _catalog()
    exact = [value for key, value in entries.items()
             if needle and needle in {key.casefold(), value["name"].casefold()}]
    matches = exact or [value for key, value in entries.items()
                        if needle in key.casefold() or needle in value["name"].casefold()]
    return {"sdk_version": SDK, "total": len(matches), "matches": matches[:limit]}
