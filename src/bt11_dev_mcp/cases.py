"""Versioned, original evaluation prompts derived from SDK migration surfaces."""
from dataclasses import dataclass

from .catalog import SDK


@dataclass(frozen=True)
class Case:
    id: str
    question: str
    answers: tuple[str, ...]
    rule: str
    api: str
    live: str | None = None


def read_case(method, target, params, namespace, positional, *, live=None, old=None):
    arguments = ", ".join(f"{name}={name}" for name in params)
    suffix = f", {arguments}" if arguments else ""
    old_arguments = ", ".join(params) if old is None else old
    question = (f"Replace the v10 expression client.{method}({old_arguments}) with a v11 "
                "synchronous read. You can use a typed read or client.read.")
    answers = [f'client.read("{target}"{suffix})']
    if namespace:
        answers.extend([f"client.{namespace}({', '.join(positional)})",
                        f"client.{namespace}({', '.join(params)})"])
    return Case(method, question, tuple(answers), f"read:{method}", target, live)


def intent_case(method, api, question, *answers):
    return Case(method, question, answers, f"write:{method}", api)


CASES = (
    read_case("get_balance", "balance", ["coldkey_ss58"], "balances.get",
              ["address=coldkey_ss58"], live="balance"),
    read_case("get_balances", "balances", ["coldkey_ss58s"], "balances.get_many",
              ["addresses=coldkey_ss58s"], live="balances", old="*coldkey_ss58s"),
    read_case("get_existential_deposit", "existential_deposit", [], "balances.existential_deposit",
              [], live="existential_deposit"),
    read_case("get_stake", "stake", ["coldkey_ss58", "hotkey_ss58", "netuid"], "staking.get",
              ["coldkey_ss58=coldkey_ss58", "hotkey_ss58=hotkey_ss58", "netuid=netuid"]),
    read_case("get_stake_info_for_coldkey", "stake_for_coldkey", ["coldkey_ss58"],
              "staking.stake_for_coldkey", ["coldkey_ss58=coldkey_ss58"]),
    read_case("get_stake_info_for_coldkeys", "stake_for_coldkeys", ["coldkey_ss58s"],
              "staking.stake_for_coldkeys", ["coldkey_ss58s=coldkey_ss58s"]),
    read_case("all_subnets", "subnets", [], "subnets.all", [], live="subnets"),
    read_case("get_subnet_info", "subnet", ["netuid"], "subnets.info", ["netuid=netuid"], live="subnet"),
    read_case("get_subnet_burn_cost", "subnet_registration_cost", [],
              "subnets.subnet_registration_cost", [], live="subnet_registration_cost"),
    read_case("recycle", "burn", ["netuid"], "subnets.burn", ["netuid=netuid"], live="burn"),
    read_case("get_subnet_price", "alpha_price", ["netuid"], "prices.alpha_price", ["netuid=netuid"]),
    read_case("get_subnet_prices", "alpha_prices", [], "prices.alpha_prices", []),
    read_case("get_subnet_hyperparameters", "subnet_hyperparameters", ["netuid"],
              "subnets.subnet_hyperparameters", ["netuid=netuid"]),
    Case("metagraph", "Replace client.metagraph(netuid) with a synchronous read yielding typed per-neuron records. Use netuid.",
         ("client.subnets.metagraph(netuid=netuid)", "client.subnets.metagraph(netuid)"),
         "read:metagraph", "metagraph", "metagraph"),
    read_case("get_uid_for_hotkey_on_subnet", "uid", ["hotkey_ss58", "netuid"], "neurons.uid",
              ["hotkey_ss58=hotkey_ss58", "netuid=netuid"], live="uid"),
    read_case("weights", "weights", ["netuid"], "weights.weights", ["netuid=netuid"]),
    intent_case("transfer", "Transfer", "Construct the v11 intent replacing a legacy TAO transfer. Use dest_ss58 and amount_tao.",
                "bt.Transfer(dest_ss58=dest_ss58, amount_tao=amount_tao)"),
    intent_case("add_stake", "AddStake", "Construct the v11 intent replacing add_stake, without an explicit price limit. Use hotkey_ss58, netuid, amount_tao.",
                "bt.AddStake(hotkey_ss58=hotkey_ss58, netuid=netuid, amount_tao=amount_tao)"),
    intent_case("unstake", "RemoveStake", "Construct the v11 intent replacing unstake. Use hotkey_ss58, netuid, amount_alpha.",
                "bt.RemoveStake(hotkey_ss58=hotkey_ss58, netuid=netuid, amount_alpha=amount_alpha)"),
    intent_case("burned_register", "BurnedRegister", "Construct the v11 paid neuron registration intent for the wallet's default hotkey. Use netuid.",
                "bt.BurnedRegister(netuid=netuid)"),
    intent_case("register_subnet", "RegisterSubnet", "Construct the intent that creates a subnet using the owner's default hotkey.",
                "bt.RegisterSubnet()"),
    intent_case("root_register", "RootRegister", "Construct the v11 intent that replaces the root_register method using the wallet's default hotkey.",
                "bt.RootRegister()", "bt.RootRegister(hotkey_ss58=wallet.hotkey.ss58_address)",
                "bt.RootRegister(hotkey_ss58=None)"),
    intent_case("start_call", "StartCall", "Construct the v11 intent that replaces start_call and activates netuid.",
                "bt.StartCall(netuid=netuid)"),
    intent_case("serve_axon", "ServeAxon", "Construct a chain advertisement intent replacing serve_axon. Use netuid, ip, port and leave all other parameters at defaults.",
                "bt.ServeAxon(netuid=netuid, ip=ip, port=port)"),
    intent_case("set_weights", "SetWeights", f"Construct the v{SDK} intent replacing set_weights with the supplied uids and weights lists. Use netuid and version_key as well.",
                "bt.SetWeights(netuid=netuid, uids=uids, weights=weights, version_key=version_key)"),
    intent_case("set_delegate_take", "SetTake", "Construct an intent replacing set_delegate_take that automatically chooses increase or decrease for the supplied float take.",
                "bt.SetTake(take=take)"),
    Case("config", "Replace bt.Subtensor(config=config) with an explicit client constructor using the variable network directly.",
         ("bt.Subtensor(network=network)", "bt.Subtensor(network)"), "constructor:config", "Subtensor"),
    Case("force-shield", f"For an already constructed intent and wallet, call the v{SDK} client's synchronous execute method and require Shield with no public fallback.",
         ("client.execute(intent, wallet, shielded=True)", "client.execute(intent=intent, wallet=wallet, shielded=True)"),
         "shield:mev_protection", "Subtensor.execute"),
)
