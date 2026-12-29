from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import labels
import proof

EX = proof.ROOT / "examples/labels"


class LabelTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a = self.root / "reference.txt"
        self.b = self.root / "dub.txt"
        self.both("1\t1\thead\n2\t2\tdoor\n4\t4\ttail\n")

    def both(self, text):
        for p in (self.a, self.b):
            p.write_text(text, encoding="utf8")

    def pair(self):
        return labels.pair(self.a, self.b, 5)

    def test_synthetic_labels_match_the_independent_sample_session(self):
        s = labels.pair(EX / "reference.txt", EX / "dub.txt", 5)
        published = proof.load(proof.ROOT / "examples/verified.json")["hidden-splice"]
        self.assertEqual(proof.load(EX / "report.json"), {"dub": published})
        row = labels.inspect(s)["dub"]
        self.assertEqual(row, {k: published[k] for k in row})
        text = labels.track(s, published)
        self.assertEqual(text, (EX / "review.txt").read_text())
        self.assertIn("3.000000\t11.000000\tINSPECT_EDIT", text)
        self.assertIn("8.090000\t8.090000\tMarker 3", text)
        self.assertIn(proof.sha(proof.PACK / "bendcheck.json")[:12], text)

    def test_regions_follow_dub_clock_not_reference(self):
        self.b.write_text("1.1\t1.1\thead\n2.19\t2.19\tdoor\n4.1\t4.1\ttail\n")
        s = self.pair()
        row = labels.inspect(s)["dub"]
        row["verified_query"] = proof.load(EX / "report.json")["dub"]["verified_query"]
        output = labels.track(s, row)
        self.assertTrue(output.startswith("1.100000\t4.100000\tINSPECT_EDIT"))
        self.assertIn("2.190000\t2.190000\tMarker 2 | residual 90 ms", output)

    def test_exact_boundary_and_one_microsecond_over(self):
        for end, expected in [("2.005", "KEEP"), ("2.005001", "INSPECT_EDIT")]:
            self.b.write_text(f"1\t1\thead\n{end}\t{end}\tdoor\n4\t4\ttail\n")
            self.assertEqual(labels.inspect(self.pair())["dub"]["decision"], expected)

    def test_unicode_bom_windows_and_zero(self):
        self.both("\ufeff0.000000\t0\tinício\r\n0.000001\t0.000001\t音\r\n1\t1\tfim\r\n")
        self.assertEqual(self.pair()["reference"], [0, 1, 1000000])

    def test_no_mispairing(self):
        for change in ("other", "head", " door", "door\textra", ""):
            self.b.write_text(self.a.read_text().replace("door", change))
            with self.assertRaises(ValueError):
                self.pair()
        self.both("0\t0\ta\n1\t1\tb\n2\t2\ta\n")
        with self.assertRaises(ValueError):
            self.pair()

    def test_refuse_region_spectral_labels_and_unordered_points(self):
        for text in ("1\t2\thead", "\\\t500\t600", "4\t4\thead"):
            self.both(f"{text}\n2\t2\tdoor\n4\t4\ttail\n")
            with self.assertRaises(ValueError):
                self.pair()

    def test_refuse_ambiguous_precision(self):
        for raw in ("0.0000001", "1.", "1e-1", "-1", "1,4", "NaN", "inf", " 0"):
            with self.assertRaises(ValueError):
                labels.micros(raw)

    def test_no_output_on_verification_failure(self):
        dest = self.root / "result"
        with patch.object(proof, "verify", side_effect=ValueError("bad receipt")):
            with self.assertRaisesRegex(ValueError, "bad receipt"):
                labels.export(self.pair(), dest)
        self.assertFalse(dest.exists())

    def test_existing_directory_refused_before_query(self):
        with patch.object(proof, "verify") as verify:
            with self.assertRaisesRegex(ValueError, "new output"):
                labels.export(self.pair(), self.root)
            verify.assert_not_called()

    def test_whole_span_for_all_global_actions(self):
        published = proof.load(proof.ROOT / "examples/verified.json")
        for name, expected in [("control", "KEEP"), ("late", "preview -20 ms"),
                               ("stretch", "5000 ppm")]:
            row = published[name]
            text = labels.track(self.pair(), row)
            self.assertTrue(text.startswith("1.000000\t4.000000\t"))
            self.assertEqual(text.count("\n"), 1)
            self.assertIn(expected, text)
            self.assertIn(proof.sha(proof.PACK / (row["rule"] + ".json"))[:12], text)
