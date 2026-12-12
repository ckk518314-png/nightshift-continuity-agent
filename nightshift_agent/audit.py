"""Continuity audit for a short-drama production folder.

Pure stdlib so the exact same code runs locally (mock disk = a directory)
and inside an Archil serverless exec microVM with the disk mounted at
/mnt/archil. No network, no API keys.

Manifests are untrusted input: every field is type-checked and malformed
structure is recorded as an audit error instead of crashing the run
(Codex review 2026-12-08, high severity).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

REQUIRED_PLATFORMS = ["youtube", "douyin", "xiaohongshu", "bilibili"]
WARNING_SECONDS = 3  # house rule: warning card is exactly 3s


def _is_number(v) -> bool:
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and (not isinstance(v, float) or math.isfinite(v)))


def _safe_relpath(root: Path, value) -> Path | None:
    """Resolve manifest paths, rejecting absolute, traversal, and symlink escapes."""
    if not isinstance(value, str) or not value:
        return None
    p = Path(value)
    if p.is_absolute() or ".." in p.parts:
        return None
    try:
        root = root.resolve()
        resolved = (root / p).resolve()
        resolved.relative_to(root)
    except (OSError, RuntimeError, ValueError):
        return None
    return resolved


def audit(root: Path) -> dict:
    root = Path(root)
    issues: list[dict] = []

    def err(ep, msg):
        issues.append({"severity": "error", "ep": ep, "msg": msg})

    def warn(ep, msg):
        issues.append({"severity": "warn", "ep": ep, "msg": msg})

    episodes = 0
    seen_ep: dict[int, str] = {}

    ep_dir = root / "episodes"
    files = sorted(ep_dir.glob("*.json")) if ep_dir.is_dir() else []
    if not files:
        err(None, "no episode manifests found under episodes/")

    for f in files:
        manifest_path = _safe_relpath(root, f.relative_to(root).as_posix())
        if manifest_path is None:
            err(None, f"{f.name}: manifest path escapes production folder")
            continue
        try:
            ep = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            err(None, f"{f.name}: unreadable JSON ({e})")
            continue
        if not isinstance(ep, dict):
            err(None, f"{f.name}: manifest is not a JSON object")
            continue
        episodes += 1

        n = ep.get("ep")
        if not isinstance(n, int) or isinstance(n, bool):
            err(None, f"{f.name}: invalid episode number {n!r}")
            n = None
        elif n in seen_ep:
            err(n, f"duplicate episode number {n} ({seen_ep[n]} and {f.name})")
        else:
            seen_ep[n] = f.name

        # assets referenced must exist on the disk, inside the folder
        assets = ep.get("assets", [])
        if not isinstance(assets, list):
            err(n, f"assets is not a list ({type(assets).__name__})")
            assets = []
        for asset in assets:
            path = _safe_relpath(root, asset)
            if path is None:
                err(n, f"asset path escapes production folder: {asset!r}")
            elif not path.exists():
                err(n, f"missing asset file: {asset}")

        cover = ep.get("cover")
        if not cover:
            warn(n, "no separate cover set")
        else:
            path = _safe_relpath(root, cover)
            if path is None:
                err(n, f"cover path escapes production folder: {cover!r}")
            elif not path.exists():
                err(n, f"cover file missing: {cover}")

        warning = ep.get("warning_seconds")
        if not _is_number(warning):
            warn(n, f"warning card duration missing/invalid ({warning!r}), "
                    f"house rule is {WARNING_SECONDS}s")
        elif warning != WARNING_SECONDS:
            warn(n, f"warning card is {warning}s, house rule is {WARNING_SECONDS}s")

        # subtitle timing: valid intervals, overlaps and long silences
        raw_subs = ep.get("subtitles", [])
        if not isinstance(raw_subs, list):
            err(n, f"subtitles is not a list ({type(raw_subs).__name__})")
            raw_subs = []
        subs = []
        for s in raw_subs:
            if (not isinstance(s, dict) or not _is_number(s.get("start"))
                    or not _is_number(s.get("end"))):
                err(n, f"subtitle entry missing numeric start/end: {s!r}")
                continue
            if s["start"] < 0 or s["end"] < s["start"]:
                err(n, f"subtitle interval invalid: {s['start']}s->{s['end']}s")
                continue
            subs.append(s)
        subs.sort(key=lambda s: s["start"])
        for prev, cur in zip(subs, subs[1:]):
            if cur["start"] < prev["end"]:
                err(n, f"subtitle overlap at {cur['start']}s")
            elif cur["start"] - prev["end"] > 4.0:
                warn(n, f"subtitle gap {prev['end']}s->{cur['start']}s (>4s silence)")

        # publish checklist completeness
        platforms = ep.get("platforms", {})
        if not isinstance(platforms, dict):
            err(n, f"platforms is not an object ({type(platforms).__name__})")
            platforms = {}
        for p in REQUIRED_PLATFORMS:
            if platforms.get(p) not in ("published", "scheduled"):
                warn(n, f"{p}: not published/scheduled ({platforms.get(p, 'missing')})")

    errors = sum(1 for i in issues if i["severity"] == "error")
    warns = sum(1 for i in issues if i["severity"] == "warn")
    # An empty/unreadable folder is not "85/100 ready" — it is not ready.
    score = 0 if episodes == 0 else max(0, 100 - errors * 15 - warns * 5)
    return {"episodes": episodes, "errors": errors, "warnings": warns,
            "readiness_score": score, "issues": issues}


def render_markdown(report: dict) -> str:
    lines = ["# NightShift continuity audit", "",
             f"- Episodes scanned: {report['episodes']}",
             f"- Errors: {report['errors']}  Warnings: {report['warnings']}",
             f"- Publish-readiness score: **{report['readiness_score']}/100**", ""]
    if not report["issues"]:
        lines.append("All clear. Ship it.")
    for i in report["issues"]:
        tag = "ERROR" if i["severity"] == "error" else "warn "
        ep = f"EP{i['ep']}" if i["ep"] is not None else "----"
        lines.append(f"- [{tag}] {ep}: {i['msg']}")
    return "\n".join(lines) + "\n"
