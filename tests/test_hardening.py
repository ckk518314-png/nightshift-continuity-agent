"""Regression tests for the Codex 2026-12-08 high-severity findings."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nightshift_agent.audit import audit
from nightshift_agent.archil_adapter import (
    run_remote_audit, run_second_vm_readback, upload_tree)


def make_root(manifests: dict) -> Path:
    root = Path(tempfile.mkdtemp())
    (root / "episodes").mkdir()
    for name, body in manifests.items():
        (root / "episodes" / name).write_text(
            body if isinstance(body, str) else json.dumps(body))
    return root


class AuditRobustnessTest(unittest.TestCase):
    def test_malformed_manifests_do_not_crash(self):
        root = make_root({
            "a.json": [1, 2, 3],                                  # not an object
            "b.json": {"ep": [2], "assets": "x", "subtitles": [{"start": 1}],
                       "platforms": []},                          # wrong types
            "c.json": {"ep": True},                               # bool is not ep 1
            "d.json": {"ep": 1, "assets": ["../secret.txt", "\x00bad"],
                       "cover": "/etc/passwd",
                       "subtitles": [{"start": 5, "end": 2}]},    # escapes + bad interval
        })
        r = audit(root)  # must not raise
        msgs = " | ".join(i["msg"] for i in r["issues"])
        self.assertIn("not a JSON object", msgs)
        self.assertIn("invalid episode number", msgs)
        self.assertIn("assets is not a list", msgs)
        self.assertIn("escapes production folder", msgs)
        self.assertIn("subtitle interval invalid", msgs)
        self.assertGreater(r["errors"], 0)

    def test_empty_folder_scores_zero(self):
        r = audit(Path(tempfile.mkdtemp()))
        self.assertEqual(r["readiness_score"], 0)

    def test_fixed_sample_scores_100(self):
        r = audit(Path(__file__).parent.parent / "sample_data_fixed")
        self.assertEqual((r["errors"], r["warnings"], r["readiness_score"]),
                         (0, 0, 100))

    def test_non_finite_subtitle_times_are_rejected(self):
        root = make_root({"ep01.json": {
            "ep": 1,
            "subtitles": [{"start": float("nan"), "end": float("inf")}],
        }})
        r = audit(root)
        self.assertIn("subtitle entry missing numeric start/end",
                      " ".join(i["msg"] for i in r["issues"]))

    def test_manifest_symlink_cannot_read_outside_production_folder(self):
        root = make_root({})
        outside = Path(tempfile.mkdtemp()) / "outside.json"
        outside.write_text(json.dumps({"ep": 1}))
        (root / "episodes" / "linked.json").symlink_to(outside)
        r = audit(root)
        self.assertEqual(r["episodes"], 0)
        self.assertIn("manifest path escapes production folder",
                      " ".join(i["msg"] for i in r["issues"]))

    def test_asset_symlink_cannot_escape_production_folder(self):
        root = make_root({"ep01.json": {"ep": 1, "assets": ["assets/outside.txt"]}})
        (root / "assets").mkdir()
        outside = Path(tempfile.mkdtemp()) / "outside.txt"
        outside.write_text("outside production data")
        (root / "assets" / "outside.txt").symlink_to(outside)
        r = audit(root)
        self.assertIn("asset path escapes production folder",
                      " ".join(i["msg"] for i in r["issues"]))


class FakeDisk:
    """In-memory stand-in recording every object/exec call."""
    name = "fake-disk"

    def __init__(self, existing=()):
        self.objects = {k: b"old" for k in existing}
        self.deleted = []
        self.exec_cmds = []

    def put_object(self, key, body):
        self.objects[key] = body if isinstance(body, bytes) else body.encode()

    def get_object(self, key):
        return self.objects[key]

    def list_objects(self, prefix="", recursive=False):
        return SimpleNamespace(objects=[SimpleNamespace(key=k)
                                        for k in self.objects])

    def delete_objects(self, keys):
        self.deleted.extend(keys)
        for k in keys:
            self.objects.pop(k, None)

    def exec(self, cmd):
        self.exec_cmds.append(cmd)
        return SimpleNamespace(exit_code=0, stdout="ok", stderr="")


class UploadSafetyTest(unittest.TestCase):
    def test_stale_managed_objects_deleted_others_kept(self):
        root = make_root({"ep01.json": {"ep": 1}})
        disk = FakeDisk(existing=["episodes/ep02-duplicate.json",
                                  "reports/latest-audit.md",
                                  "unrelated/keep.txt"])
        upload_tree(disk, root)
        self.assertIn("episodes/ep02-duplicate.json", disk.deleted)
        self.assertIn("reports/latest-audit.md", disk.deleted)
        self.assertIn("unrelated/keep.txt", disk.objects)

    def test_secret_and_hidden_files_refuse_upload(self):
        root = make_root({"ep01.json": {"ep": 1}})
        (root / ".env").write_text("ARCHIL_API_KEY=x")
        with self.assertRaises(SystemExit):
            upload_tree(FakeDisk(), root)

    def test_secret_like_directory_refuses_upload(self):
        root = make_root({"ep01.json": {"ep": 1}})
        secret_dir = root / "secrets"
        secret_dir.mkdir()
        (secret_dir / "api.json").write_text('{"token": "not-a-real-token"}')
        with self.assertRaises(SystemExit):
            upload_tree(FakeDisk(), root)

    def test_symlink_refuses_upload(self):
        root = make_root({"ep01.json": {"ep": 1}})
        (root / "assets").mkdir()
        (root / "assets" / "link.txt").symlink_to("/etc/hostname")
        with self.assertRaises(SystemExit):
            upload_tree(FakeDisk(), root)

    def test_two_separate_execs_with_boot_ids(self):
        disk = FakeDisk()
        run_remote_audit(disk)
        run_second_vm_readback(disk)
        self.assertEqual(len(disk.exec_cmds), 2)
        self.assertTrue(all("boot_id" in c for c in disk.exec_cmds))
        self.assertIn("cat reports/latest-audit.md", disk.exec_cmds[1])


if __name__ == "__main__":
    unittest.main()
