"""Minimal OpenAI-compatible chat client with a hard budget, plus a deterministic mock for tests.

The budget is enforced *before* each call (calls and tokens), so a run can never exceed the cap by more than the
calls already in flight. Usage is appended to a ledger file so totals survive restarts.
"""
from __future__ import annotations
import json, os, random, threading, time, urllib.error, urllib.request


class BudgetExceeded(RuntimeError):
    pass


class Ledger:
    """Thread-safe running totals, persisted as JSON lines (one line per completed call)."""

    def __init__(self, path: str | None, max_calls: int, max_total_tokens: int):
        self.path, self.max_calls, self.max_total_tokens = path, max_calls, max_total_tokens
        self.lock = threading.Lock()
        self.calls = self.prompt_tokens = self.completion_tokens = 0
        self.cost = 0.0
        self.by_model: dict[str, dict] = {}
        self.in_flight = 0
        if path and os.path.exists(path):
            for line in open(path):
                self._add(json.loads(line), persist=False)

    def _add(self, rec: dict, persist: bool = True):
        self.calls += 1
        self.prompt_tokens += rec.get("prompt_tokens", 0)
        self.completion_tokens += rec.get("completion_tokens", 0)
        self.cost += rec.get("cost", 0.0) or 0.0
        m = self.by_model.setdefault(rec.get("model", "?"), {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "cost": 0.0})
        m["calls"] += 1; m["prompt_tokens"] += rec.get("prompt_tokens", 0); m["completion_tokens"] += rec.get("completion_tokens", 0)
        m["cost"] += rec.get("cost", 0.0) or 0.0
        if persist and self.path:
            with open(self.path, "a") as f:
                f.write(json.dumps(rec) + "\n")

    def reserve(self):
        with self.lock:
            if self.calls + self.in_flight >= self.max_calls:
                raise BudgetExceeded(f"call budget reached ({self.max_calls})")
            if self.prompt_tokens + self.completion_tokens >= self.max_total_tokens:
                raise BudgetExceeded(f"token budget reached ({self.max_total_tokens})")
            self.in_flight += 1

    def release(self, rec: dict | None):
        with self.lock:
            self.in_flight -= 1
            if rec is not None:
                self._add(rec)

    def summary(self) -> dict:
        return {"calls": self.calls, "prompt_tokens": self.prompt_tokens, "completion_tokens": self.completion_tokens,
                "total_tokens": self.prompt_tokens + self.completion_tokens, "reported_cost_usd": round(self.cost, 4),
                "by_model": self.by_model}


class ChatClient:
    def __init__(self, api_base: str, api_key: str, ledger: Ledger, timeout: int = 300, retries: int = 5):
        self.api_base, self.api_key, self.ledger, self.timeout, self.retries = api_base.rstrip("/"), api_key, ledger, timeout, retries

    def chat(self, model: str, messages: list[dict], max_tokens: int, temperature: float, extra: dict | None = None) -> dict:
        """Returns {"text", "prompt_tokens", "completion_tokens", "model"}. Retries transient errors with backoff."""
        self.ledger.reserve()
        rec = None
        try:
            body = json.dumps({"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": temperature, **(extra or {})}).encode()
            last = None
            for attempt in range(self.retries):
                req = urllib.request.Request(self.api_base + "/chat/completions", data=body,
                                             headers={"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"})
                try:
                    d = json.load(urllib.request.urlopen(req, timeout=self.timeout))
                    u = d.get("usage") or {}
                    text = (d["choices"][0]["message"].get("content") or "").strip()
                    rec = {"model": model, "prompt_tokens": u.get("prompt_tokens", 0), "completion_tokens": u.get("completion_tokens", 0),
                           "cost": u.get("cost", 0.0), "ts": time.time()}
                    if not text:
                        if attempt >= 1:
                            raise RuntimeError("empty completion twice (likely ran out of tokens)")
                        raise ValueError("empty completion")
                    return {"text": text, **rec}
                except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError, KeyError, json.JSONDecodeError) as e:
                    last = e
                    code = getattr(e, "code", None)
                    if code in (400, 401, 403, 404):
                        raise
                    time.sleep(min(60, 2 ** attempt + random.random()))
            raise RuntimeError(f"giving up after {self.retries} attempts: {last}")
        finally:
            self.ledger.release(rec)


class MockClient:
    """Deterministic stand-in for tests and dry runs. Agent calls echo whether a skill was loaded; judge calls prefer the
    response containing PREFER (or tie when neither does), so tests can script outcomes."""

    def __init__(self, ledger: Ledger, judge_fn=None):
        self.ledger, self.judge_fn = ledger, judge_fn

    def chat(self, model, messages, max_tokens, temperature, extra=None):
        self.ledger.reserve()
        rec = {"model": model, "prompt_tokens": 100, "completion_tokens": 50, "cost": 0.0, "ts": 0}
        try:
            system = messages[0]["content"] if messages and messages[0]["role"] == "system" else ""
            user = messages[-1]["content"]
            if "Response A" in user and "Response B" in user:
                text = self.judge_fn(user) if self.judge_fn else json.dumps({"winner": "tie", "reason": "mock"})
            else:
                text = "<html><body>" + ("SKILL-ARM " if "<skill>" in system else "BASE-ARM ") + user[:40] + "</body></html>"
            return {"text": text, **rec}
        finally:
            self.ledger.release(rec)
