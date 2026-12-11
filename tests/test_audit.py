import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nightshift_agent.audit import audit

class AuditTest(unittest.TestCase):
    def test_sample_data_catches_known_issues(self):
        r = audit(Path(__file__).parent.parent / "sample_data")
        msgs = " | ".join(i["msg"] for i in r["issues"])
        self.assertEqual(r["episodes"], 3)
        self.assertIn("duplicate episode number 2", msgs)
        self.assertIn("missing asset file: assets/ep02-voice.txt", msgs)
        self.assertIn("subtitle overlap", msgs)
        self.assertIn("warning card is 12s", msgs)
        self.assertLess(r["readiness_score"], 100)

if __name__ == "__main__":
    unittest.main()
