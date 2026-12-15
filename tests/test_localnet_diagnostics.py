import asyncio
import subprocess

import pytest

from bt11_dev_mcp.localnet import IMAGE, Localnet, LocalnetError


def test_missing_docker_binary(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(LocalnetError, match="Install Docker and put docker on PATH"):
        asyncio.run(Localnet(tmp_path / "fixture").up())


def test_unavailable_docker_daemon(tmp_path, monkeypatch):
    monkeypatch.setenv("DOCKER_HOST", "unix:///not-running.sock")
    monkeypatch.delenv("DOCKER_CONTEXT", raising=False)

    def docker(*args):
        assert args[0] == "version"
        return subprocess.CompletedProcess(args, 1, "", "Cannot connect to Docker")

    chain = Localnet(tmp_path)
    monkeypatch.setattr(chain, "docker", docker)
    with pytest.raises(LocalnetError, match="Start Docker, then run docker info"):
        asyncio.run(chain.up())


@pytest.mark.parametrize("pull_exit", [0, 1])
def test_missing_localnet_image(tmp_path, monkeypatch, pull_exit):
    calls = []

    def docker(*args, **kwargs):
        calls.append(args)
        if args == ("image", "inspect", IMAGE):
            return subprocess.CompletedProcess(args, 1, "", f"No such image: {IMAGE}")
        assert args == ("pull", IMAGE)
        return subprocess.CompletedProcess(args, pull_exit, "", "Registry unreachable")

    chain = Localnet(tmp_path)
    monkeypatch.setattr(chain, "docker", docker)
    if pull_exit:
        with pytest.raises(LocalnetError, match=f"Run docker pull {IMAGE}"):
            chain.ensure_image()
    else:
        chain.ensure_image()
    assert calls == [("image", "inspect", IMAGE), ("pull", IMAGE)]
