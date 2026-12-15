import json
import sys

import pytest

from bt11_dev_mcp.cli import main


def run(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["bt11", "scan", *args])
    return main(), capsys.readouterr().out


def test_grouped_scan_snapshot(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "validator.py").write_text(
        "import bittensor as bt\ns = bt.Subtensor()\ns.set_weights(wallet, n, u, w)\n"
        "def read(subtensor):\n    return subtensor.get_balance(addr)\n"
    )
    status, text = run(monkeypatch, capsys, ".", "--check")
    assert status == 1
    assert text == """bt11-dev-mcp · SDK 11.3.12 · MUST FIX
Files 1  |  Must fix 1  |  Review 1  |  Errors 0

Must fix
  validator.py:3  write:set_weights → SetWeights

Review
  validator.py:5  read:get_balance → balance (name inferred)

Next  bt11 rule write:set_weights
"""
    status, raw = run(monkeypatch, capsys, ".", "--format", "json")
    assert status == 0
    report = json.loads(raw)
    assert set(report) == {"files", "findings", "sdk_version", "errors", "truncated"}
    assert [h["confidence"] for h in report["findings"]] == ["high", "low"]
    _, raw = run(monkeypatch, capsys, ".", "--format", "sarif")
    assert [h["level"] for h in json.loads(raw)["runs"][0]["results"]] == ["error", "warning"]


def test_clean_snapshot_and_incomplete_scan(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert "NO SUPPORTED FILES" in run(monkeypatch, capsys, ".")[1]
    source = tmp_path / "app.py"
    source.write_text("import bittensor as bt\n")
    assert run(monkeypatch, capsys, ".") == (0, """bt11-dev-mcp · SDK 11.3.12 · NO FINDINGS
Files 1  |  Must fix 0  |  Review 0  |  Errors 0

Next  bt11 scan --check -- .
""")
    source.write_text("def bad(\n")
    status, text = run(monkeypatch, capsys, ".", "--check")
    assert status == 2 and "INCOMPLETE" in text and "app.py" in text


@pytest.mark.parametrize("args", ["", "scan", "lookup", "rule", "scaffold", "benchmark",
                                  "localnet", "localnet up", "localnet seed",
                                  "localnet inspect", "localnet weights", "localnet reset"])
def test_help(monkeypatch, capsys, args):
    monkeypatch.setattr(sys, "argv", ["bt11", *args.split(), "--help"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 0 and "usage: bt11" in capsys.readouterr().out
