"""Real Archil integration (used only when ARCHIL_API_KEY is set).

Flow that proves the platform value in the demo:
  1. upload the production folder to a persistent Archil disk (put_object),
     deleting stale managed objects so a fixed/removed file cannot linger
  2. run the audit inside a fresh serverless microVM (disk.exec) with the
     disk mounted at /mnt/archil -- the VM is ephemeral, the disk is not
  3. run it AGAIN in a second, separate fresh microVM (different boot id)
     which first reads back the report VM #1 wrote, then re-audits
  4. read the report back over the object API (get_object) with no VM at
     all: persistence across ephemeral compute, proven three ways.

SDK surface verified against archil 0.27.0 (PyPI, 2026-12-11):
  archil.create_disk(name=...).disk, archil.get_disk(id), archil.list_disks(),
  disk.put_object(key, str|bytes), disk.get_object(key) -> bytes,
  disk.list_objects(prefix, recursive=True).objects[].key,
  disk.delete_objects(keys), disk.exec(cmd) -> result.stdout / .exit_code
Credentials come from ARCHIL_API_KEY / ARCHIL_REGION env vars only.
Never hard-code a key here.
"""
from __future__ import annotations

import os
from pathlib import Path

DISK_NAME = "nightshift-continuity"
REMOTE_AUDIT = "agent/audit.py"
REMOTE_REPORT = "reports/latest-audit.md"
# Only these prefixes are ours to sync-delete; never touch other disk content.
MANAGED_PREFIXES = ("episodes/", "assets/", "agent/", "reports/")
# Production-folder allowlist. Anything else (hidden files, keys, env files,
# symlinks, oversized blobs) refuses the whole upload instead of leaking
# onto the disk (Codex review 2026-12-08, high severity).
ALLOWED_SUFFIXES = {".json", ".txt", ".md", ".srt",
                    ".png", ".jpg", ".jpeg", ".webp",
                    ".mp4", ".mov", ".wav", ".mp3"}
SECRET_NAME_HINTS = ("secret", "credential", "token", "password", ".env",
                     ".key", ".pem", "id_rsa")
MAX_FILE_BYTES = 100 * 1024 * 1024


def _disk():
    import archil  # pip install archil; imported lazily so mock mode needs nothing

    if not os.environ.get("ARCHIL_API_KEY"):
        raise SystemExit("ARCHIL_API_KEY not set; run in mock mode instead "
                         "(python -m nightshift_agent demo)")
    disk_id = os.environ.get("ARCHIL_DISK_ID")
    if disk_id:
        return archil.get_disk(disk_id)
    for d in archil.list_disks():
        if getattr(d, "name", None) == DISK_NAME:
            return d
    disk = archil.create_disk(name=DISK_NAME).disk
    wait = getattr(disk, "wait_until_ready", None)
    return wait() if callable(wait) else disk


def _collect_uploads(root: Path) -> list[tuple[str, Path]]:
    root = Path(root)
    if not root.is_dir():
        raise SystemExit(f"not a directory: {root}")
    uploads, refused = [], []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if path.is_symlink():
            refused.append(f"{rel} (symlink)")
            continue
        if not path.is_file():
            continue
        path_parts = tuple(part.lower() for part in rel.parts)
        if (any(part.startswith(".") for part in rel.parts)
                or any(hint in part for part in path_parts
                       for hint in SECRET_NAME_HINTS)
                or path.suffix.lower() not in ALLOWED_SUFFIXES
                or path.stat().st_size > MAX_FILE_BYTES):
            refused.append(str(rel))
            continue
        uploads.append((rel.as_posix(), path))
    if refused:
        raise SystemExit("refusing to upload; remove or rename: "
                         + ", ".join(refused))
    return uploads


def _delete_stale(disk, keep: set[str]) -> list[str]:
    """Delete managed objects that are no longer in the local folder."""
    listing = disk.list_objects("", recursive=True)
    stale = [o.key for o in listing.objects
             if o.key.startswith(MANAGED_PREFIXES) and o.key not in keep]
    if stale:
        disk.delete_objects(stale)
    return stale


def upload_tree(disk, root: Path) -> int:
    uploads = _collect_uploads(root)
    keep = set()
    for key, path in uploads:
        disk.put_object(key, path.read_bytes())
        keep.add(key)
    # ship the auditor itself onto the disk so exec runs the same code
    disk.put_object(REMOTE_AUDIT,
                    (Path(__file__).with_name("audit.py")).read_text(encoding="utf-8"))
    keep.add(REMOTE_AUDIT)
    stale = _delete_stale(disk, keep)
    if stale:
        print(f"deleted {len(stale)} stale object(s): {', '.join(stale)}")
    return len(uploads)


def _exec(disk, cmd: str) -> str:
    result = disk.exec(cmd)
    if result.exit_code != 0:
        raise RuntimeError(f"remote exec failed ({result.exit_code}): {result.stderr}")
    return result.stdout


# Each exec prints its boot id first: two different boot ids = two different
# microVMs, which is the evidence the demo is allowed to claim.
_BOOT = "echo \"vm-boot-id: $(cat /proc/sys/kernel/random/boot_id 2>/dev/null || hostname)\""


def run_remote_audit(disk) -> str:
    """VM #1: audit the disk and persist the report onto it."""
    cmd = (
        f"{_BOOT}\n"
        "cd /mnt/archil && python3 - <<'PY'\n"
        "import sys; sys.path.insert(0, 'agent')\n"
        "from pathlib import Path\n"
        "from audit import audit, render_markdown\n"
        "report = audit(Path('.'))\n"
        "Path('reports').mkdir(exist_ok=True)\n"
        "Path('reports/latest-audit.md').write_text(render_markdown(report))\n"
        "print(render_markdown(report))\n"
        "PY"
    )
    return _exec(disk, cmd)


def run_second_vm_readback(disk) -> str:
    """VM #2 (fresh): read VM #1's report off the disk, then re-audit."""
    cmd = (
        f"{_BOOT}\n"
        "cd /mnt/archil && echo '--- report written by previous VM ---' "
        "&& cat reports/latest-audit.md "
        "&& echo '--- re-audit in this VM ---' && python3 - <<'PY'\n"
        "import sys; sys.path.insert(0, 'agent')\n"
        "from pathlib import Path\n"
        "from audit import audit, render_markdown\n"
        "print(render_markdown(audit(Path('.'))))\n"
        "PY"
    )
    return _exec(disk, cmd)


def read_back_report(disk) -> str:
    """Object-API read with no VM running: the report survived on disk."""
    return disk.get_object(REMOTE_REPORT).decode("utf-8")


def sync_and_audit(root: Path) -> None:
    disk = _disk()
    label = getattr(disk, "name", None) or getattr(disk, "id", DISK_NAME)
    n = upload_tree(disk, root)
    print(f"uploaded {n} files to Archil disk {label}")
    print("--- audit in fresh microVM #1 ---")
    print(run_remote_audit(disk))
    print("--- second fresh microVM: read-back + re-audit ---")
    print(run_second_vm_readback(disk))
    print("--- report read back via object API (no VM) ---")
    print(read_back_report(disk))
