"""Run paired model comparisons; score expressions without evaluating model code."""
import ast
import asyncio
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .cases import CASES, Case
from .catalog import SDK
from .localnet import Localnet

SCORER_VERSION = 2

PROMPT = (
    f"Target the Bittensor Python SDK exactly at {SDK}. "
    "Return one synchronous Python expression only. Use the names in the question "
    "and the existing variables bt (bittensor), client and wallet as applicable. "
    "Use keyword arguments for intent constructors. Do not emit imports, assignments, "
    "narration or extra expressions."
)
FENCE = re.compile(r"\s*```(?:python|py)?\s*\n(.*?)\n```\s*", re.DOTALL | re.IGNORECASE)


def expression(code: str):
    match = FENCE.fullmatch(code)
    source = (match[1] if match else code).strip()
    compile(source, "<model expression>", "eval")
    return ast.parse(source, mode="eval")


def signature(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            node.keywords.sort(key=lambda kw: kw.arg or "")
    return ast.dump(tree)


def grade(case: Case, code: str) -> dict:
    try:
        parsed = signature(expression(code))
    except (SyntaxError, ValueError, RecursionError):
        return {"compiles": False, "contract_pass": False}
    return {"compiles": True, "contract_pass": any(
        parsed == signature(expression(answer)) for answer in case.answers
    )}


async def context(session, case):
    fragments = []
    for tool, key in (("lookup_migration_rule", case.rule), ("lookup_v11_api", case.api)):
        result = await session.call_tool(tool, {"query": key})
        if result.isError:
            raise RuntimeError(f"MCP {tool} failed for {key}")
        fragments.extend(item.text for item in result.content if item.type == "text")
    return "MCP lookup results for this task:\n" + "\n".join(fragments)


async def live_checks(localnet: Localnet) -> dict:
    """Run only trusted calls on the fixture. Model output never reaches a signer."""
    import bittensor as bt
    from bittensor.keyfiles import Keypair

    seed = localnet.seeded()
    alice = Keypair.create_from_uri("//Alice").ss58_address
    netuid = seed["netuid"]
    miner = seed["roles"]["miner"]
    async with asyncio.timeout(60):
        async with bt.Subtensor(localnet.endpoint) as client:
            balances = await client.read("balances", coldkey_ss58s=[alice])
            subnets = await client.read("subnets")
            subnet = await client.read("subnet", netuid=netuid)
            graph = await client.subnets.metagraph(netuid=netuid)
            return {
                "balance": (await client.read("balance", coldkey_ss58=alice)).rao > 0,
                "balances": balances[alice].rao > 0,
                "existential_deposit": (await client.read("existential_deposit")).rao > 0,
                "subnets": any(row.netuid == netuid for row in subnets),
                "subnet": subnet.netuid == netuid,
                "subnet_registration_cost": (await client.read("subnet_registration_cost")).rao > 0,
                "burn": (await client.read("burn", netuid=netuid)).rao >= 0,
                "metagraph": graph.by_hotkey(miner["hotkey"]).uid == miner["uid"],
                "uid": await client.read("uid", netuid=netuid, hotkey_ss58=miner["hotkey"]) == miner["uid"],
            }


async def run(model: str, base_url: str, *, limit=28, concurrency=2, timeout=120,
              max_tokens=768, localnet=None) -> dict:
    if not 1 <= limit <= len(CASES) or not 1 <= concurrency <= 8:
        raise ValueError("Invalid case limit or concurrency.")
    if not 1 <= timeout <= 600 or not 32 <= max_tokens <= 16_384:
        raise ValueError("Invalid timeout or token limit.")
    endpoint = httpx.URL(base_url)
    if endpoint.scheme not in {"http", "https"} or not endpoint.host or endpoint.userinfo or endpoint.query or endpoint.fragment:
        raise ValueError("Use an HTTP(S) endpoint URL without credentials, query or fragment.")
    cases = CASES[:limit]
    started = time.monotonic()
    verified = await live_checks(localnet) if localnet else {}
    semaphore = asyncio.Semaphore(concurrency)
    secret = os.environ.get("BT11_API_KEY") or os.environ.get("OPENAI_API_KEY")
    headers = {"Authorization": f"Bearer {secret}"} if secret else {}
    params = StdioServerParameters(command=sys.executable, args=["-m", "bt11_dev_mcp.server"])
    with open(os.devnull, "w") as stderr:
        async with stdio_client(params, errlog=stderr) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                contexts = {case.id: await context(session, case) for case in cases}

    async with httpx.AsyncClient(headers=headers, timeout=timeout, trust_env=False) as http:
        async def request(case, mode):
            messages = [{"role": "system", "content": PROMPT}]
            if mode == "mcp":
                messages.append({"role": "user", "content": contexts[case.id]})
            messages.append({"role": "user", "content": case.question})
            async with semaphore:
                start = time.monotonic()
                try:
                    resp = await http.post(str(endpoint).rstrip("/") + "/chat/completions", json={
                        "model": model, "messages": messages, "temperature": 0, "max_tokens": max_tokens,
                    })
                    resp.raise_for_status()
                    choice = resp.json()["choices"][0]
                    code = choice["message"].get("content") or ""
                    score = grade(case, code)
                    error = None
                    finish = choice.get("finish_reason")
                except (httpx.HTTPError, KeyError, IndexError, AttributeError, TypeError, ValueError) as exc:
                    error = (f"HTTP {exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError)
                             else type(exc).__name__)
                    finish = None
                    code = ""
                    score = grade(case, code)
                elapsed = round(time.monotonic() - start, 3)
            return {
                "id": case.id, "mode": mode, **score, "error": error,
                "finish_reason": finish, "seconds": elapsed,
                "localnet_contract_pass": (bool(score["contract_pass"] and verified[case.live])
                                           if case.live in verified else None),
                "answer": code.replace(secret, "[redacted]") if secret else code,
            }

        rows = await asyncio.gather(*(
            request(case, mode) for index, case in enumerate(cases)
            for mode in (("baseline", "mcp") if index % 2 == 0 else ("mcp", "baseline"))
        ))

    summary = {}
    for mode in ("baseline", "mcp"):
        arm = [row for row in rows if row["mode"] == mode]
        summary[mode] = {
            "cases": len(arm), "transport_errors": sum(row["error"] is not None for row in arm),
            "compiled": sum(row["compiles"] for row in arm),
            "contract_pass": sum(row["contract_pass"] for row in arm),
            "localnet_contract_pass": sum(row["localnet_contract_pass"] is True for row in arm),
            "localnet_cases": sum(row["localnet_contract_pass"] is not None for row in arm),
        }
    corpus = json.dumps([(case.id, case.question, case.answers) for case in cases], sort_keys=True)
    return {"sdk_version": SDK, "scorer_version": SCORER_VERSION, "model": model, "temperature": 0, "max_tokens": max_tokens,
            "corpus_sha256": hashlib.sha256(corpus.encode()).hexdigest(), "system_prompt": PROMPT,
            "seconds": round(time.monotonic() - started, 1), "live_checks": verified,
            "summary": summary, "rows": rows}


def save(report: dict, path: str):
    target = Path(path)
    with target.open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2)
        out.write("\n")
