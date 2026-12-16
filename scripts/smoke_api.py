#!/usr/bin/env python3
"""Smoke-test the JSON API and the MCP tools of a running Skill Atlas server.

Usage: python scripts/smoke_api.py http://127.0.0.1:8765
Exits non-zero on the first failed check.
"""
import asyncio, json, sys, urllib.error, urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765").rstrip("/")
failures = []


def get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=120) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        failures.append(msg)


st, body = get("/healthz")
check(st == 200 and body == {"ok": True}, f"GET /healthz -> {st}")

st, body = get("/stats")
rows = (body or {}).get("rows", 0)
check(st == 200 and rows > 1_000_000, f"GET /stats -> {st}, rows={rows}")

st, body = get("/skills/search?q=terraform+module&verdict=use&limit=3")
res = (body or {}).get("results", [])
check(st == 200 and len(res) > 0 and all(r.get("verdict") == "use" for r in res),
      f"GET /skills/search?q=terraform+module&verdict=use -> {st}, {len(res)} results, all verdict=use")

st, body = get("/skills/search?q=zzzqqqxyz")
check(st == 200 and (body or {}).get("count") == 0, f"GET /skills/search with no match -> {st}")

sid = res[0]["skill_id"] if res else 1
st, body = get(f"/skills/{sid}/verdict")
check(st == 200 and (body or {}).get("skill_id") == sid, f"GET /skills/{sid}/verdict -> {st}")
st, body = get(f"/skills/{sid}/canonical")
check(st == 200 and "canonical_id" in (body or {}), f"GET /skills/{sid}/canonical -> {st}")
st, _ = get("/skills/999999999/verdict")
check(st == 404, f"GET /skills/999999999/verdict -> {st} (expected 404)")
st, _ = get("/skills/search?q=x&limit=abc")
check(st == 400, f"GET /skills/search?limit=abc -> {st} (expected 400)")


async def mcp_checks():
    from mcp import Client
    async with Client(BASE + "/mcp") as c:
        tools = sorted(t.name for t in (await c.list_tools()).tools)
        required = {"find_canonical", "get_skill_verdict", "search_skills"}
        missing = sorted(required - set(tools))
        check(not missing, f"MCP tools/list -> {tools}" + (f", missing {missing}" if missing else ""))
        r = await c.call_tool("search_skills", {"query": "terraform", "verdict": "use", "limit": 2})
        text = "".join(getattr(x, "text", "") for x in r.content)
        n = len(json.loads(text).get("results", [])) if text.startswith("{") else 0
        check(not r.is_error and n > 0, f"MCP search_skills terraform -> {n} results")
        r = await c.call_tool("get_skill_verdict", {"skill_id": 999999999})
        text = "".join(getattr(x, "text", "") for x in r.content)
        check("not_found" in text, "MCP get_skill_verdict unknown id -> not_found")


asyncio.run(mcp_checks())

if failures:
    print(f"smoke_api: FAIL ({len(failures)} checks)")
    sys.exit(1)
print("smoke_api: OK")
