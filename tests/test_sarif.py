import json

from bt11_dev_mcp.cli import main


def test_sarif_preserves_repository_location_and_check_exit(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / "src"
    directory.mkdir()
    target = directory / "legacy version.py"
    target.write_text("import bittensor as bt\nbt.MockSubtensor()\n")
    monkeypatch.setattr("sys.argv", ["bt11", "scan", str(target), "--format", "sarif", "--check"])
    assert main() == 1
    result = json.loads(capsys.readouterr().out)
    assert result["version"] == "2.1.0"
    run = result["runs"][0]
    assert run["invocations"][0]["executionSuccessful"]
    assert run["tool"]["driver"]["rules"][0]["id"] == "symbol:MockSubtensor"
    location = run["results"][0]["locations"][0]["physicalLocation"]
    assert location["artifactLocation"]["uri"] == "src/legacy%20version.py"
    assert location["region"] == {"startLine": 2}


def test_sarif_reports_incomplete_scans(tmp_path, monkeypatch, capsys):
    (tmp_path / "bad.py").write_text("def bad(\n")
    monkeypatch.setattr("sys.argv", ["bt11", "scan", str(tmp_path), "--format", "sarif", "--check"])
    assert main() == 2
    run = json.loads(capsys.readouterr().out)["runs"][0]
    assert run["results"] == []
    invocation = run["invocations"][0]
    assert not invocation["executionSuccessful"]
    assert "bad.py" in invocation["toolExecutionNotifications"][0]["message"]["text"]
