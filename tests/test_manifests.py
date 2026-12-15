import pytest
from bt11_dev_mcp.scanner import scan_legacy_bt


def test_dependencies_and_docs(tmp_path):
    (tmp_path / "requirements-dev.txt").write_text(
        "# bittensor==8\nbittensor[torch] == 10.3.0\nbittensor_wallet==4.0.1\n"
        "bittensor-cli==9.21.0\nbittensor>=10.3\nother-bittensor==1\n"
    )
    (tmp_path / "pyproject.toml").write_text(
        '[project]\ndescription="bittensor==8"\ndependencies=["bittensor>=9,<11"]\n'
        '[project.optional-dependencies]\ncli=["bittensor-cli"]\n'
        '[tool.poetry.dependencies]\nbittensor = { version = "^10.2" }\n'
        '[tool.poetry.group.test.dependencies]\nbittensor-wallet = "4.0.1"\n'
    )
    (tmp_path / "README.md").write_text(
        'Use --json-output alone\n$ btcli query subnet \\\n --subtensor.network=test\n'
        'Run \x60btcli --wallet.name dev\x60 now\nbtcli -- --json-output\n'
    )
    (tmp_path / "Dockerfile").write_text(
        'RUN pip install "bittensor==9.*" \\\n bittensor-cli==9 bittensor-wallet==4\n'
        'RUN btcli --no-prompt\nCMD ["btcli", "--json-output"]\n'
        '# RUN pip install bittensor==9\nRUN pip install bittensor==11.3.12\n'
    )
    result = scan_legacy_bt(str(tmp_path))
    assert result["files"] == 4 and not result["errors"]
    assert [(h["line"], h["legacy"]) for h in result["findings"]] == [
        (1, "bittensor"), (2, "bittensor-cli"), (2, "bittensor-wallet"),
        (3, "--no-prompt"), (4, "--json-output"),
        (3, "--subtensor.network"), (4, "--wallet.name"),
        (3, "bittensor"), (5, "bittensor-cli"), (7, "bittensor"), (9, "bittensor-wallet"),
        (2, "bittensor"), (3, "bittensor-wallet"), (4, "bittensor-cli"),
    ]


@pytest.mark.parametrize("spec", ["==11.3.12", ">=10", "!=10.1.0", "<=11", ">=11,<12", ""])
def test_valid_constraints(tmp_path, spec):
    f = tmp_path / "requirements.txt"
    f.write_text("bittensor" + spec)
    assert scan_legacy_bt(str(f))["findings"] == []


def test_invalid_manifest_is_incomplete(tmp_path):
    f = tmp_path / "pyproject.toml"
    f.write_text("[project\n")
    report = scan_legacy_bt(str(f))
    assert report["errors"] and not report["findings"]

def test_literal_install_and_manifest_locations(tmp_path):
    (tmp_path / "Dockerfile").write_text(
        'RUN ["python", "-m", "pip", "install", "bittensor==10.1", "bittensor-wallet==4"]\n'
        'RUN ["echo", "bittensor==10.1"]\n'
    )
    (tmp_path / "pyproject.toml").write_text(
        '[project]\ndescription="Example bittensor==10"\ndependencies=["bittensor==10"]\n'
        '[project.optional-dependencies]\nlegacy=["bittensor==10"]\n'
    )
    hits = scan_legacy_bt(str(tmp_path))["findings"]
    assert [(h["path"], h["line"]) for h in hits] == [
        ("Dockerfile", 1), ("Dockerfile", 1), ("pyproject.toml", 3), ("pyproject.toml", 5)
    ]
