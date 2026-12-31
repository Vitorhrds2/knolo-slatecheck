"""Cross-check the editor's handoff independently of the CLI receipt tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import labels
import proof

EX = proof.ROOT / "examples/labels"


class HandoffTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "review"
        self.session = labels.pair(EX / "reference.txt", EX / "dub.txt", 5)
        self.notes = {k: (proof.ROOT / "skills" / k / "SKILL.md").read_text(encoding="utf8")
                      for k in proof.QUERIES}
        for name, kw in [("verify", {}), ("collect", {"return_value": self.notes})]:
            hook = patch.object(proof, name, **kw)
            self.addCleanup(hook.stop)
            setattr(self, name, hook.start())
        labels.export(self.session, self.out)

    def test_bundled_example(self):
        labels.check_review(self.session, EX)

    def test_read_only_replay_and_legacy_outputs(self):
        files = sorted(self.out.iterdir())
        self.assertEqual(len(files), 3)
        before = [f.read_bytes() for f in files]
        labels.check_review(self.session, self.out)
        self.assertEqual(self.verify.call_count, 2)
        self.assertEqual(self.collect.call_count, 2)
        self.assertEqual(before, [f.read_bytes() for f in files])
        for name in ("report.json", "review.txt"):
            self.assertEqual((self.out / name).read_bytes(), (EX / name).read_bytes())
        self.assertNotIn("hatch-shut", (self.out / "session.sha256").read_text())

    def test_equal_offsets_and_equal_review_can_hide_another_session(self):
        other = labels.pair(EX / "reference.txt", EX / "dub.txt", 5)
        other["reference"][0] = other["takes"]["dub"][0] = 500000
        row = proof.explain_data(other, self.notes)
        self.assertEqual(row, proof.load(self.out / "report.json"))
        self.assertEqual(labels.track(other, row["dub"]), (self.out / "review.txt").read_text())
        with self.assertRaisesRegex(ValueError, "session"):
            labels.check_review(other, self.out)

    def test_name_and_budget_both_count(self):
        for change in (dict(tolerance_ms=6), dict(markers=["A"] + self.session["markers"][1:])):
            with self.assertRaisesRegex(ValueError, "session"):
                labels.check_review(dict(self.session, **change), self.out)

    def test_text_export_formatting_does_not_change_timing(self):
        for name in ("reference.txt", "dub.txt"):
            raw = (EX / name).read_text().replace(".000000", "").replace("\n", "\r\n")
            (self.root / name).write_bytes(raw.encode("utf-8-sig"))
        pair = labels.pair(self.root / "reference.txt", self.root / "dub.txt", 5)
        labels.check_review(pair, self.out)

    def test_damaged_files_are_never_repaired_in_place(self):
        for name in ("report.json", "review.txt", "session.sha256"):
            f = self.out / name
            good = f.read_bytes()
            for changed in (good[:-1], good + b"x", b""):
                f.write_bytes(changed)
                with self.assertRaisesRegex(ValueError, name):
                    labels.check_review(self.session, self.out)
                self.assertEqual(f.read_bytes(), changed)
            f.write_bytes(good)

    def test_missing_or_linked_handoff_is_not_accepted(self):
        f = self.out / "session.sha256"
        f.rename(self.root / "other")
        with self.assertRaisesRegex(ValueError, "session"):
            labels.check_review(self.session, self.out)
        f.symlink_to(self.root / "other")
        with self.assertRaisesRegex(ValueError, "session"):
            labels.check_review(self.session, self.out)

    def test_receipt_failure_stops_a_matching_handoff(self):
        self.verify.side_effect = ValueError("receipt failed")
        with self.assertRaisesRegex(ValueError, "receipt failed"):
            labels.check_review(self.session, self.out)
        self.collect.assert_called_once()
