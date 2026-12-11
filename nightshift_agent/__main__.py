"""CLI: demo (mock disk, no key) | audit <dir> | archil <dir> (real disk)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .audit import audit, render_markdown

SAMPLE = Path(__file__).resolve().parent.parent / "sample_data"


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "demo"
    if cmd == "demo":
        # Mock disk: a local directory stands in for the Archil disk so the
        # whole loop runs with no key and no cost.
        report = audit(SAMPLE)
        out = SAMPLE.parent / "reports"
        out.mkdir(exist_ok=True)
        (out / "latest-audit.md").write_text(render_markdown(report), encoding="utf-8")
        (out / "latest-audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(render_markdown(report))
        print(f"(mock disk = {SAMPLE}; report persisted to {out}/latest-audit.md)")
        return 0
    if cmd == "audit" and len(argv) > 2:
        print(render_markdown(audit(Path(argv[2]))))
        return 0
    if cmd == "archil" and len(argv) > 2:
        from .archil_adapter import sync_and_audit
        sync_and_audit(Path(argv[2]))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
