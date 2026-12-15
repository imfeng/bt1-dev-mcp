"""Run a disposable official subtensor node and seed it with dev wallets."""
import asyncio
import fcntl
import hashlib
import json
import os
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import bittensor as bt
from bittensor.keyfiles import Keypair
from bittensor.wallet import Wallet

IMAGE = "ghcr.io/raofoundation/subtensor-localnet:devnet"
LABEL = "io.bt11-dev-mcp.workspace"


class LocalnetError(RuntimeError):
    pass


class Localnet:
    def __init__(self, directory: str | Path = ".runtime", port: int = 19944):
        if type(port) is not int or not 1024 <= port <= 65535:
            raise ValueError("port must be in [1024, 65535]")
        self.directory = Path(directory).expanduser().resolve()
        self.port = port
        self.id = hashlib.sha256(os.fsencode(self.directory)).hexdigest()[:16]
        self.name = f"bt11-dev-{self.id}"
        self.endpoint = f"ws://127.0.0.1:{port}"

    @staticmethod
    def docker(*args, timeout=30):
        try:
            result = subprocess.run(
                ["docker", *args], capture_output=True, text=True, timeout=timeout, check=False,
            )
        except FileNotFoundError as error:
            raise LocalnetError("Docker CLI was not found. Install Docker and put docker on PATH.") from error
        except (OSError, subprocess.TimeoutExpired) as error:
            raise LocalnetError(f"Docker {args[0]} failed: {error}") from error
        return result

    def checked(self, *args, timeout=30):
        result = self.docker(*args, timeout=timeout)
        if result.returncode:
            raise LocalnetError(f"Docker {args[0]} failed: {result.stderr.strip()}")
        return result.stdout.strip()

    def require_local_docker(self):
        host = os.environ.get("DOCKER_HOST") if not os.environ.get("DOCKER_CONTEXT") else None
        if not host:
            host = self.checked("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
        if not host.startswith("unix://"):
            raise LocalnetError("Select a local Docker context with a Unix socket.")
        result = self.docker("version", "--format", "{{.Server.Version}}")
        if result.returncode:
            raise LocalnetError(
                "Cannot reach the local Docker daemon. Start Docker, then run docker info. "
                f"Docker reported: {result.stderr.strip()}"
            )

    def ensure_image(self):
        result = self.docker("image", "inspect", IMAGE)
        if result.returncode == 0:
            return
        if not any(message in result.stderr for message in ("No such image", "No such object")):
            raise LocalnetError(f"Docker image inspect failed: {result.stderr.strip()}")
        try:
            self.checked("pull", IMAGE, timeout=600)
        except LocalnetError as error:
            raise LocalnetError(
                f"Localnet image {IMAGE} is missing and the pull failed. "
                f"Run docker pull {IMAGE}, then retry. {error}"
            ) from error

    @contextmanager
    def locked(self):
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (self.directory / "lock").open("a") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise LocalnetError("Another operation is working on this localnet.") from error
            self.require_local_docker()
            yield

    def inspect(self, *, required=True):
        result = self.docker("container", "inspect", self.name)
        if result.returncode:
            missing = "No such container" in result.stderr or "No such object" in result.stderr
            if missing and not required:
                return None
            if missing:
                raise LocalnetError("Start this workspace's localnet first.")
            raise LocalnetError(f"Docker inspect failed: {result.stderr.strip()}")
        container = json.loads(result.stdout)[0]
        config = container["Config"]
        if (config["Labels"] or {}).get(LABEL) != self.id or config["Image"] != IMAGE:
            raise LocalnetError(f"{self.name} is outside this workspace's localnet.")
        return container

    def network(self, *, create=False):
        result = self.docker("network", "inspect", self.name)
        if result.returncode:
            if "not found" not in result.stderr:
                raise LocalnetError(f"Docker network inspect failed: {result.stderr.strip()}")
            if create:
                return self.checked("network", "create", "--driver", "bridge", "--label",
                                    f"{LABEL}={self.id}", self.name)
            return None
        network = json.loads(result.stdout)[0]
        if (network["Labels"] or {}).get(LABEL) != self.id or network["Driver"] != "bridge":
            raise LocalnetError(f"{self.name} Docker network is outside this workspace.")
        return network["Id"]

    def ready_container(self):
        container = self.inspect()
        bindings = container["NetworkSettings"]["Ports"].get("9944/tcp")
        if (not container["State"]["Running"]
                or container["HostConfig"]["NetworkMode"] != self.name
                or not self.network()
                or bindings != [{"HostIp": "127.0.0.1", "HostPort": str(self.port)}]):
            raise LocalnetError(f"Expected a running managed container on port {self.port}.")
        return container

    async def up(self, real_blocks: bool = False) -> dict:
        with self.locked():
            container = self.inspect(required=False)
            expected_mode = "False" if real_blocks else "True"
            if container is None:
                self.ensure_image()
                self.network(create=True)
                self.checked("run", "-d", "--rm", "--name", self.name,
                             "--label", f"{LABEL}={self.id}", "--network", self.name, "--publish",
                             f"127.0.0.1:{self.port}:9944", IMAGE, expected_mode, timeout=600)
            elif container["Config"]["Cmd"] != [expected_mode]:
                raise LocalnetError("Reset this localnet before switching block modes.")
            container = self.ready_container()
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                try:
                    async with asyncio.timeout(8):
                        async with bt.Subtensor(self.endpoint) as client:
                            block = await client.block()
                            fast = await client.read("is_fast_blocks")
                    if fast == real_blocks:
                        raise LocalnetError("Localnet reported a different block mode.")
                    return {"endpoint": self.endpoint, "block": block, "fast_blocks": fast,
                            "container": self.name, "image_id": container["Image"]}
                except LocalnetError:
                    raise
                except Exception as error:
                    last_error = error
                    await asyncio.sleep(1)
            raise LocalnetError(f"Localnet did not become ready: {last_error}. "
                                f"Inspect with docker logs {self.name}.")

    def seeded(self) -> dict:
        with self.locked():
            container = self.ready_container()
            receipt = self.directory / container["Id"] / "receipt.json"
            if not receipt.is_file():
                raise LocalnetError("Seed this fixture before running live benchmark checks.")
            return json.loads(receipt.read_text())

    async def seed(self, timeout: int | None = None) -> dict:
        if timeout is not None and not 5 <= timeout <= 1800:
            raise ValueError("timeout must be between 5 and 1800 seconds")
        with self.locked():
            container = self.ready_container()
            if timeout is None:
                timeout = 600 if container["Config"]["Cmd"] == ["False"] else 180
            state = self.directory / container["Id"]
            state.mkdir(mode=0o700, exist_ok=True)
            receipt = state / "receipt.json"
            if receipt.exists():
                return json.loads(receipt.read_text())
            marker = state / "seeding"
            if marker.exists():
                raise LocalnetError("Previous seed attempt may have mutated this chain. "
                                    "Inspect it or reset before trying again.")
            marker.touch(mode=0o600, exist_ok=False)
            try:
                async with asyncio.timeout(timeout):
                    async with bt.Subtensor(self.endpoint) as client:
                        result = await self._seed_chain(client, state)
            except Exception as error:
                raise LocalnetError(f"Seed stopped ({type(error).__name__}: {error}). "
                                    f"See {state / 'steps.jsonl'} for completed steps.") from error
            temp = receipt.with_suffix(".tmp")
            temp.write_text(json.dumps(result, indent=2))
            temp.replace(receipt)
            return result

    @staticmethod
    def _record(state, step, result):
        with (state / "steps.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps({"step": step, "success": result.success,
                                  "extrinsic_id": result.extrinsic_id,
                                  "outcome_unknown": bool(result.data.get("submission_outcome_unknown"))}) + "\n")
        return result.raise_for_failure()

    async def _seed_chain(self, client, state: Path) -> dict:
        # Near genesis, RPC can already respond while the first signing eras
        # and finalized chain are still settling.
        while await client.finalized_block() < 2:
            await asyncio.sleep(0.5)

        async def send(step, intent, signer, **options):
            return self._record(state, step, await client.execute(intent, signer, **options))

        alice = Keypair.create_from_uri("//Alice")
        cost = await client.read("subnet_registration_cost")
        available = await client.balances.get(alice.ss58_address)
        if available.tao < 10_000 or cost.tao > available.tao / 2:
            raise LocalnetError("Dev Alice balance or registration cost is outside the fixture budget.")
        wallets = {
            role: Wallet(name=role, hotkey="default", path=str(state / "wallets"))
            .create_new_coldkey(use_password=False, suppress=True)
            .create_new_hotkey(suppress=True)
            for role in ("owner", "validator", "miner")
        }
        for role, wallet in wallets.items():
            await send(f"fund {role}", bt.Transfer(
                dest_ss58=wallet.coldkeypub.ss58_address,
                amount_tao=cost.tao + 100 if role == "owner" else 100,
            ), alice)
        owner = wallets["owner"]
        created = await send("register subnet", bt.RegisterSubnet(), owner, registration_timeout=90)
        netuid = created.data["netuid"]
        schedule = await client.read("subnet_start_schedule", netuid=netuid)
        while await client.block() < schedule["earliest_start_block"]:
            await asyncio.sleep(1)
        await send("activate subnet", bt.StartCall(netuid=netuid), owner)
        for role in ("validator", "miner"):
            wallet = wallets[role]
            burn = await client.read("burn", netuid=netuid)
            cap = bt.Balance.from_rao(burn.rao + burn.rao // 20)
            balance = await client.balances.get(wallet.coldkeypub.ss58_address)
            if balance.tao <= cap.tao + 5:
                await send(f"top up {role}", bt.Transfer(
                    dest_ss58=wallet.coldkeypub.ss58_address, amount_tao=cap.tao + 10,
                ), alice)
            policy = await client.read("collateral_policy", netuid=netuid)
            if policy["lock_share"] == 0:
                # The managed fixture only burns disposable dev funds in this
                # branch. Use the capped runtime call to avoid Shield expiry.
                call = bt.calls.SubtensorModule.register_limit(
                    netuid=netuid, hotkey=wallet.hotkey.ss58_address, limit_price=cap.rao,
                )
                key = wallet.coldkey
                unsigned = await client.prepare_call(
                    call, address=key.ss58_address, crypto_type=key.crypto_type,
                )
                result = await client.submit_signature(unsigned, key.sign(unsigned.payload))
                self._record(state, f"register {role} (capped dev burn)", result)
            else:
                await send(f"register {role}", bt.BurnedRegister(netuid=netuid, max_burn_tao=cap), wallet)
        validator = wallets["validator"]
        address = validator.hotkey.ss58_address
        # This is a capped-size stake from a disposable wallet on our own node.
        # The local fixture uses direct inclusion, keeping SDK slippage protection.
        await send("stake validator", bt.AddStake(netuid=netuid, hotkey_ss58=address,
                                                   amount_tao=3.0), validator, shielded=False)
        while True:
            graph = await client.subnets.metagraph(netuid=netuid, commitments=False)
            registered = graph.by_hotkey(address)
            if registered and registered.total_stake.rao > 0 and registered.validator_permit:
                break
            await asyncio.sleep(1)
        roles = {}
        for role, wallet in wallets.items():
            hotkey = wallet.hotkey.ss58_address
            neuron = graph.by_hotkey(hotkey)
            if neuron is None:
                raise LocalnetError(f"{role} was not found in netuid {netuid}.")
            roles[role] = {"hotkey": hotkey, "uid": neuron.uid,
                           "stake_rao": neuron.total_stake.rao, "validator_permit": neuron.validator_permit}
        return {"netuid": netuid, "endpoint": self.endpoint, "roles": roles,
                "wallet_path": str(state / "wallets"), "wallet_hotkey": "default"}

    async def weights(self, confirm: bool = False, timeout: int = 180) -> dict:
        """Submit a single validator-to-miner row on our disposable node and verify finality."""
        if confirm is not True:
            raise ValueError("Pass explicit confirmation to sign local weights.")
        if not 5 <= timeout <= 1800:
            raise ValueError("timeout must be between 5 and 1800 seconds")
        with self.locked():
            container = self.ready_container()
            state = self.directory / container["Id"]
            if not (state / "receipt.json").is_file():
                raise LocalnetError("Seed this fixture first.")
            receipt = state / "weights.json"
            if receipt.is_file():
                return json.loads(receipt.read_text())
            marker = state / "submitting-weights"
            if marker.exists():
                raise LocalnetError("Weights may have been submitted. Inspect steps.jsonl or reset the fixture.")
            seed = json.loads((state / "receipt.json").read_text())
            if seed.get("endpoint") != self.endpoint or seed.get("wallet_path") != str(state / "wallets"):
                raise LocalnetError("Seed does not belong to this fixture.")
            try:
                async with asyncio.timeout(timeout):
                    async with bt.Subtensor(self.endpoint) as client:
                        proof = await self._write_weights(client, seed, state, marker)
            except TimeoutError as error:
                stage = "waiting for final read-back or inclusion" if marker.exists() else "waiting for the rate limit"
                raise LocalnetError(f"Timed out {stage}. Inspect steps.jsonl before resetting.") from error
            except bt.ChainError as error:
                raise LocalnetError(f"Local weights failed ({error.code}). Inspect steps.jsonl.") from error
            temp = receipt.with_suffix(".tmp")
            temp.write_text(json.dumps(proof, indent=2))
            temp.replace(receipt)
            return proof

    async def _write_weights(self, client, seed, state, marker):
        netuid = seed["netuid"]
        validator, miner = seed["roles"]["validator"], seed["roles"]["miner"]
        wallet = Wallet(name="validator", hotkey="default", path=str(state / "wallets"))
        if wallet.hotkey.ss58_address != validator["hotkey"]:
            raise LocalnetError("Validator does not match this fixture.")
        sent = {miner["uid"]: 1.0}
        intent = bt.SetWeights(netuid=netuid, weights=sent.copy())
        # Only a read-only plan may be retried. Execute at most once per fixture.
        while True:
            try:
                await client.plan(intent, wallet)
                break
            except bt.ChainError as error:
                if error.code != bt.ErrorCode.RATE_LIMITED:
                    raise
                await asyncio.sleep(2)
        graph = await client.subnets.metagraph(netuid=netuid, commitments=False)
        for role in (validator, miner):
            neuron = graph.by_hotkey(role["hotkey"])
            if neuron is None or neuron.uid != role["uid"]:
                raise LocalnetError("Seeded role changed. Reset the fixture.")
        if not graph.by_hotkey(validator["hotkey"]).validator_permit:
            raise LocalnetError("Validator lacks a permit. Inspect the fixture.")
        if (await client.weights.weights(netuid)).get(validator["uid"]):
            raise LocalnetError("Expected an empty validator row before the demo.")
        reveal = await client.read("commit_reveal_enabled", netuid=netuid)
        if self.ready_container()["Id"] != state.name:
            raise LocalnetError("Managed fixture changed before weights submission.")
        marker.touch(mode=0o600, exist_ok=False)
        result = await client.execute(intent, wallet)
        self._record(state, "set weights", result)
        while True:
            block = await client.finalized_block()
            rows = await client.weights.weights(netuid, block=block)
            received = rows.get(validator["uid"])
            if received:
                if received != sent:
                    raise LocalnetError("Finalized validator row differs from the submitted weights.")
                with (state / "steps.jsonl").open("a", encoding="utf-8") as log:
                    log.write(json.dumps({"step": "verify weights", "success": True,
                                          "finalized_block": block}) + "\n")
                # JSON keys are strings, including in a replay of the saved receipt.
                return {"netuid": netuid, "validator_uid": validator["uid"], "validator_permit": True,
                        "commit_reveal": reveal, "reveal_round": result.data.get("reveal_round"),
                        "extrinsic_id": result.extrinsic_id, "finalized_block": block,
                        "sent": {str(k): v for k, v in sent.items()},
                        "read_back": {str(k): v for k, v in received.items()}}
            await asyncio.sleep(1)

    async def metagraph(self, netuid: int) -> dict:
        if type(netuid) is not int or not 0 <= netuid <= 65535:
            raise ValueError("netuid must be in [0, 65535]")
        with self.locked():
            self.ready_container()
            async with asyncio.timeout(30):
                async with bt.Subtensor(self.endpoint) as client:
                    graph = await client.subnets.metagraph(netuid=netuid, commitments=False)
        if graph is None:
            raise LocalnetError(f"No metagraph for netuid {netuid}.")
        return {"netuid": graph.netuid, "block": graph.block, "name": graph.name,
                "neurons": [{"uid": n.uid, "hotkey": n.hotkey, "axon": n.axon,
                             "validator_permit": n.validator_permit} for n in graph]}

    def reset(self, confirm: bool = False) -> dict:
        if confirm is not True:
            raise ValueError("Pass explicit confirmation to discard this localnet's chain.")
        with self.locked():
            container = self.inspect(required=False)
            if container:
                self.checked("rm", "-f", container["Id"])
            network = self.network()
            if network:
                self.checked("network", "rm", network)
            return {"removed": container is not None, "container": self.name}
