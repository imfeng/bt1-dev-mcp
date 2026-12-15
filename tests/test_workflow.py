"""Exercise the consumer workflow's actual scan line, without a GitHub account."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
import yaml


@pytest.mark.parametrize("source, status", [
    ("import bittensor as bt\nbt.Subtensor().set_weights(w,n,u,v)\n", 1),
    ("import bittensor as bt\nbt.Subtensor().subnets.metagraph(1)\n", 0),
    ("def broken(\n", 2),
])
def test_consumer_scan_command(tmp_path, source, status):
    example = Path(__file__).resolve().parents[1] / "examples/bt11-scan.yml"
    workflow = yaml.safe_load(example.read_text())
    assert workflow["permissions"]["security-events"] == "write"
    steps = workflow["jobs"]["migration"]["steps"]
    scan = next(step for step in steps if step.get("id") == "scan")
    upload = steps[-1]
    assert "steps.scan.outcome == 'failure'" in upload["if"]
    assert upload["uses"].startswith("github/codeql-action/upload-sarif@")
    assert upload["with"]["sarif_file"] == "${{ runner.temp }}/bt11.sarif"
    repo = tmp_path / "subnet"
    repo.mkdir()
    (repo / "validator.py").write_text(source)
    env = dict(os.environ, RUNNER_TEMP=str(tmp_path),
               PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])
    run = subprocess.run(["bash", "-eo", "pipefail", "-c", scan["run"]], cwd=repo, env=env)
    assert run.returncode == status
    report = json.loads((tmp_path / "bt11.sarif").read_text())
    assert report["version"] == "2.1.0"
    data = report["runs"][0]
    assert data["invocations"][0]["executionSuccessful"] == (status != 2)
    if status == 1:
        finding, = data["results"]
        assert finding["ruleId"] == "write:set_weights"
        location = finding["locations"][0]["physicalLocation"]
        assert location["artifactLocation"]["uri"] == "validator.py"
        assert location["region"]["startLine"] == 2
    else:
        assert not data["results"]
