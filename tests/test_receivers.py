import pytest
from bt11_dev_mcp.scanner import scan_legacy_bt


def test_parents_are_import_scoped_and_order_independent(tmp_path):
    pkg = tmp_path / "src" / "pkg"
    pkg.mkdir(parents=True)
    (pkg / "zbase.py").write_text("""import bittensor as bt
class Parent:
    def __init__(self, wire: "bt.Subtensor"):
        self.rpc = wire
        self.graph = self.rpc.metagraph(1)
""")
    (pkg / "other.py").write_text("class Parent: pass\n")
    (pkg / "a.py").write_text("""from .zbase import Parent as Base
from pkg.other import Parent
class Intermediate(Base): pass
class Validator(Intermediate):
    def tick(self):
        self.rpc.set_weights(wallet, 1, uids, weights)
        self.graph.sync()
class Independent(Parent):
    def tick(self):
        self.rpc.set_weights(1)
""")
    result = scan_legacy_bt(str(tmp_path))
    assert not result["errors"]
    assert [(h["line"], h["id"], h["confidence"]) for h in result["findings"]] == [
        (6, "write:set_weights", "high"), (7, "graph:sync", "high"), (5, "read:metagraph", "high")
    ]


@pytest.mark.parametrize("annotation, confidence", [
    ("", "low"), (': "bt.subtensor"', "high"), (': "bt.Subtensor | None"', "high"),
    (': "Optional[bt.Subtensor]"', "high"), (": Ledger", None)
])
def test_attribute_alias_carries_confidence(tmp_path, annotation, confidence):
    f = tmp_path / "checks.py"
    f.write_text(f"""import bittensor as bt
class Service:
    def __init__(self, subtensor{annotation}):
        self.rpc = subtensor
    def run(self):
        client = self.rpc
        client.get_current_block()
""")
    hits = scan_legacy_bt(str(f))["findings"]
    assert [h["confidence"] for h in hits] == ([confidence] if confidence else [])


def test_shadowed_clients_and_modern_code(tmp_path):
    f = tmp_path / "modern.py"
    f.write_text("""import bittensor as bt
from bittensor.wallet import Wallet
s = bt.Subtensor()
s.weights.weights(netuid=1)
s.subnets.metagraph(1)
db.set_weights(1)
def check(s, subtensor: Ledger):
    s.get_balance(1)
    subtensor.get_balance(1)
    bt = database
    bt.wallet(1)
[s.get_balance(1) for s in databases]
for s in databases:
    s.get_balance(1)
class Service:
    def __init__(self):
        self.subtensor = db
    def run(self):
        self.subtensor.get_balance(1)
""")
    assert scan_legacy_bt(str(f))["findings"] == []


def test_aliases_constructor_calls_and_logging(tmp_path):
    (tmp_path / "a.py").write_text("""import bittensor as bt
from bittensor.utils.weight_utils import convert_weights_and_uids_for_emit
bt.wallet(config=cfg)
bt.metagraph(1)
bt.axon()
bt.dendrite()
bt.logging.info("a")
bt.logging.debug("b")
bt.Subtensor().get_balance(addr)
bt.Subtensor.add_args(parser)
""")
    (tmp_path / "b.py").write_text("from bittensor.utils import weight_utils\nimport bittensor as b\nb.logging.info('c')\n")
    findings = scan_legacy_bt(str(tmp_path))["findings"]
    assert [f["id"] for f in findings] == [
        "symbol:weight_utils", "symbol:wallet", "constructor:config", "symbol:metagraph",
        "symbol:axon", "symbol:dendrite", "symbol:logging", "read:get_balance",
        "symbol:add_args", "symbol:weight_utils", "symbol:logging"
    ]

def test_class_fields_overrides_and_nested_strings(tmp_path):
    (tmp_path / "base.py").write_text("""import bittensor as bt
class Parent:
    rpc = bt.Subtensor()
    def __init__(self, wire: Optional["bt.Subtensor"]):
        self.api = wire
""")
    (tmp_path / "run.py").write_text("""from base import Parent
class Client(Parent):
    def run(self):
        self.api.get_current_block()
        self.rpc.set_weights(w,n,u,v)
class Store(Parent):
    rpc = db
    def run(self):
        self.rpc.set_weights(w,n,u,v)
class Rebound:
    def __init__(self):
        import bittensor as bt
        self.subtensor = bt.Subtensor()
        self.subtensor = db
    def run(self):
        self.subtensor.get_balance(addr)
""")
    result = scan_legacy_bt(str(tmp_path))
    assert not result["errors"]
    assert [(f["line"], f["confidence"]) for f in result["findings"]] == [(4, "high"), (5, "high")]
