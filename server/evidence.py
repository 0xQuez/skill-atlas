"""Measured utility evidence (from eval/utility) and GitHub URL / content-sha lookup helpers.

The utility pilot writes eval/utility/run/evidence.json: one entry per evaluated skill_id with its win rate against
the same agent without the skill, a 90% interval, a status (proven / no_lift / hurts) and links to the outputs.
This module is the only place the service reads it, so the tier rule (tiers.py) stays a pure function of its inputs.
"""
from __future__ import annotations
import json, os, re
from urllib.parse import urlparse

STATUSES = ("proven", "no_lift", "hurts")
_SHA = re.compile(r"^[0-9a-f]{40}$")


def parse_github_url(url: str) -> tuple[str, str | None]:
    """'https://github.com/Owner/Repo/blob/main/skills/x/SKILL.md' -> ('owner/repo', 'skills/x/SKILL.md').
    Accepts blob/tree URLs, raw.githubusercontent.com, a bare 'owner/repo', and a skill folder (SKILL.md is appended).
    Raises ValueError for anything that is not a GitHub repository URL."""
    u = (url or "").strip()
    if not u:
        raise ValueError("empty url")
    if "://" not in u and not u.startswith(("github.com", "raw.githubusercontent.com")):
        parts = [p for p in u.split("/") if p]
        if len(parts) == 2:
            return "/".join(parts).lower(), None
        raise ValueError("not a GitHub URL")
    if "://" not in u:
        u = "https://" + u
    p = urlparse(u)
    host = p.netloc.lower().removeprefix("www.")
    seg = [s for s in p.path.split("/") if s]
    if host == "raw.githubusercontent.com":
        if len(seg) < 3:
            raise ValueError("not a GitHub file URL")
        repo, rest = seg[:2], seg[3:]          # owner/repo/<ref>/path...
    elif host == "github.com":
        if len(seg) < 2:
            raise ValueError("not a GitHub repository URL")
        repo, rest = seg[:2], []
        if len(seg) > 3 and seg[2] in ("blob", "tree"):
            rest = seg[4:]                     # owner/repo/blob/<ref>/path...
    else:
        raise ValueError("not a GitHub URL")
    path = "/".join(rest) or None
    if path and not path.lower().endswith(".md"):
        path = path.rstrip("/") + "/SKILL.md"
    return "/".join(repo).lower().removesuffix(".git"), path


def is_sha(s: str) -> bool:
    return bool(_SHA.match((s or "").strip().lower()))


class Evidence:
    """Read-only view over evidence.json. A missing file means "nothing evaluated yet", not an error."""

    def __init__(self, path: str | None):
        self.path = path
        self.by_id: dict[int, dict] = {}
        if path and os.path.exists(path):
            for k, v in json.load(open(path)).items():
                if v.get("status") not in STATUSES:
                    raise ValueError(f"evidence for {k}: unknown status {v.get('status')!r}")
                self.by_id[int(k)] = v
        self.by_sha = {v["file_sha"]: k for k, v in self.by_id.items() if v.get("file_sha")}

    def status(self, skill_id: int | None) -> str | None:
        e = self.by_id.get(int(skill_id)) if skill_id is not None else None
        return e["status"] if e else None

    def get(self, skill_id: int | None) -> dict | None:
        return self.by_id.get(int(skill_id)) if skill_id is not None else None

    def categories(self) -> list[str]:
        return sorted({v["category"] for v in self.by_id.values()})

    def leaderboard(self, category: str) -> list[dict]:
        """Evaluated skills in a category, best measured lift first. Ties broken by the interval's lower bound
        (more certain first), then skill_id so the order is stable."""
        rows = [{"skill_id": k, **v} for k, v in self.by_id.items() if v["category"] == category]
        return sorted(rows, key=lambda r: (-r["win_rate"], -r["ci_low"], r["skill_id"]))
