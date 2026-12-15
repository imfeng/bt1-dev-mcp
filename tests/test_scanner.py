from pathlib import Path
import subprocess
import sys

import bittensor as bt

import pytest

from bt11_dev_mcp.catalog import RULES, _RULES, lookup_migration_rule, lookup_v11_api
from bt11_dev_mcp.scanner import scan_legacy_bt

# Original snippets adapted from the callable surface in the bittensor 10.3.1
# wheel, bittensor/core/subtensor.py. The fixture code is never executed.
LEGACY_METHODS = [
    ("get_balance(addr)", "read:get_balance"),
    ("get_balances(a, b)", "read:get_balances"),
    ("get_existential_deposit()", "read:get_existential_deposit"),
    ("get_stake(cold, hot, netuid)", "read:get_stake"),
    ("get_stake_info_for_coldkey(cold)", "read:get_stake_info_for_coldkey"),
    ("get_stake_info_for_coldkeys(colds)", "read:get_stake_info_for_coldkeys"),
    ("all_subnets()", "read:all_subnets"),
    ("get_all_subnets_info()", "read:get_all_subnets_info"),
    ("get_subnet_info(netuid)", "read:get_subnet_info"),
    ("get_subnet_burn_cost()", "read:get_subnet_burn_cost"),
    ("get_current_block()", "read:get_current_block"),
    ("recycle(netuid)", "read:recycle"),
    ("get_subnet_price(netuid)", "read:get_subnet_price"),
    ("get_subnet_prices()", "read:get_subnet_prices"),
    ("get_subnet_hyperparameters(netuid)", "read:get_subnet_hyperparameters"),
    ("get_uid_for_hotkey_on_subnet(hot, netuid)", "read:get_uid_for_hotkey_on_subnet"),
    ("metagraph(netuid)", "read:metagraph"),
    ("neurons_lite(netuid)", "read:neurons_lite"),
    ("weights(netuid)", "read:weights"),
    ("transfer(wallet, addr, amount)", "write:transfer"),
    ("add_stake(wallet, hotkey_ss58=hot, netuid=netuid, amount=amount)", "write:add_stake"),
    ("unstake(wallet, netuid, hot, amount)", "write:unstake"),
    ("burned_register(wallet, netuid)", "write:burned_register"),
    ("register_subnet(wallet)", "write:register_subnet"),
    ("set_weights(wallet, netuid, uids, weights)", "write:set_weights"),
    ("set_subnet_identity(wallet, netuid, subnet_name='demo')", "write:set_subnet_identity"),
]


@pytest.mark.parametrize(("call", "rule"), LEGACY_METHODS)
def test_legacy_signatures_detected(tmp_path, call, rule):
    file = tmp_path / "legacy.py"
    file.write_text(f"from bittensor import Subtensor as Client\ns = Client()\ns.{call}\n")
    result = scan_legacy_bt(str(file))
    assert [(hit["id"], hit["line"]) for hit in result["findings"]] == [(rule, 3)]


def test_class_and_async_demo():
    root = Path(__file__).resolve().parents[1]
    report = scan_legacy_bt(str(root / "examples/legacy_subnet.py"))
    assert {hit["id"] for hit in report["findings"]} == {
        "constructor:config", "read:metagraph", "write:set_weights",
        "symbol:AsyncSubtensor", "read:get_balance",
    }


def test_unknown_receivers_and_modern_calls_are_ignored(tmp_path):
    file = tmp_path / "fixture.py"
    file.write_text(
        "import bittensor as bt\n"
        "s = bt.Subtensor()\n"
        "def other(s):\n"
        "    return s.get_balance('example')\n"
        "s.balances.get('example')\n"
        "db.set_weights([], [])\n"
        "s.execute(intent, wallet, shielded=True)\n"
        "# bt.AsyncSubtensor(config=config)\n"
    )
    assert scan_legacy_bt(str(file))["findings"] == []


def test_shell_and_python_cli_cases(tmp_path):
    (tmp_path / "go.sh").write_text(
        "# btcli --json-output\n"
        "btcli query subnet \\\n"
        "  --subtensor.network=local --json-output\n"
        "echo 'btcli --wallet.name foo'\n"
    )
    (tmp_path / "go.py").write_text(
        "from subprocess import run\n"
        "import bittensor as bt\n"
        "run(['btcli', 'tx', 'transfer', '--wallet.name', 'dev'])\n"
        "s = bt.Subtensor()\n"
        "s.add_stake(wallet, mev_protection=False)\n"
    )
    result = scan_legacy_bt(str(tmp_path))
    assert {(hit["id"], hit["line"]) for hit in result["findings"]} == {
        ("cli:--wallet.name", 3), ("cli:--subtensor.network", 3), ("cli:--json-output", 3),
        ("write:add_stake", 5), ("shield:mev_protection", 5),
    }


def test_incomplete_scans_are_explicit(tmp_path):
    (tmp_path / "a.py").write_text("def broken(")
    (tmp_path / "b.py").write_text("import bittensor as bt\nbt.MockSubtensor()\n")
    (tmp_path / "outside.py").symlink_to(tmp_path / "b.py")
    result = scan_legacy_bt(str(tmp_path), max_files=1)
    assert result["truncated"] and result["errors"][0]["path"] == "a.py"
    assert scan_legacy_bt(str(tmp_path))["files"] == 2


def test_catalog_maps_every_rule_to_a_pinned_operation():
    assert len(RULES) == len(_RULES), "Duplicate migration rule ID"
    for rule in RULES.values():
        assert lookup_migration_rule(rule["id"]) == [rule]
        if rule["operation"]:
            assert lookup_v11_api(rule["operation"])["total"] >= 1
    weights = lookup_v11_api("set-weights")["matches"][0]
    assert "uids" in weights["input_schema"]["properties"]
    assert "shielded" in lookup_v11_api("Subtensor.execute")["matches"][0]["python"]
    assert lookup_v11_api("AsyncSubtensor")["total"] == 0


def test_migration_guidance_matches_wheel_behavior():
    weights = bt.SetWeights(netuid=1, weights={3: 0.5})
    assert (weights.uids, weights.weights) == ([3], [0.5])
    assert "uids omitted" in lookup_migration_rule("write:set_weights")[0]["guidance"]
    assert "proxied_carrier" in lookup_v11_api("Subtensor.execute")["matches"][0]["python"]
    assert bt.SetSubnetIdentity(netuid=1, subnet_name="demo").subnet_name == "demo"
    registration = lookup_v11_api("BurnedRegister")["matches"][0]
    assert ("SubtensorModule", "register_limit") in map(tuple, registration["wraps"])
    assert bt.BurnedRegister.mev_shield_required

    btcli = Path(sys.executable).with_name("btcli")
    result = subprocess.run(
        [str(btcli), "--wallet.name", "demo", "--no-prompt", "--version"],
        check=True, capture_output=True, text=True, timeout=15,
    )
    assert result.stdout.strip() == "11.3.12"
    assert "alias" in lookup_migration_rule("cli:--no-prompt")[0]["guidance"]
