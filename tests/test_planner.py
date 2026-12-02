import contextlib
from datetime import date
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import tempfile
import unittest

import planner


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.as_of = date(2026, 12, 2)
        self.root = Path(__file__).resolve().parents[1]

    def status(self, state, end, renewal, proposed):
        return planner.evaluate(("alias", state, end, renewal, proposed), self.as_of)["status"]

    def test_same_day_and_next_day(self):
        end = date(2027, 2, 26)
        self.assertEqual(self.status("active", end, "off", end), "hold_within_term")
        self.assertEqual(self.status("active", end, "off", date(2027, 2, 27)), "recheck_after_term")

    def test_missing_or_renewing(self):
        p = date(2027, 2, 27)
        self.assertEqual(self.status("active", None, "off", p), "hold_unverified")
        for mode in ("on", "unknown"):
            self.assertEqual(self.status("active", date(2027, 1, 1), mode, p), "hold_renewal")

    def test_paused_even_after_date(self):
        self.assertEqual(self.status("paused", date(2027, 1, 1), "off", date(2027, 2, 27)), "hold_paused")

    def test_past_proposal_marked(self):
        actual = planner.evaluate(("a", "unknown", None, "unknown", date(2026, 11, 1)), self.as_of)
        self.assertTrue(actual["proposal_in_past"])

    def test_demo_public_cli(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(planner.main([str(self.root / "demo.csv"), "--as-of", "2026-12-02"]), 0)
        result = json.loads(out.getvalue())
        self.assertEqual(len(result["india_milestones"]), 3)
        self.assertEqual([item["status"] for item in result["books"]], [
            "hold_within_term", "hold_renewal", "recheck_after_term", "hold_paused",
            "check_other_rights", "hold_unverified"
        ])

    def test_html_private_and_escaped(self):
        class Tags(HTMLParser):
            tags = []
            def handle_starttag(self, tag, attrs):
                self.tags.append(tag)
        row = planner.evaluate(("<script>fake</script>", "unknown", None, "unknown", self.as_of), self.as_of)
        page = planner.dashboard([row], self.as_of)
        check = Tags()
        check.feed(page)
        self.assertNotIn("script", check.tags)
        self.assertIn("&lt;script&gt;", page)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "plan.html"
            args = [str(self.root / "demo.csv"), "--as-of", "2026-12-02", "--html", str(output)]
            self.assertEqual(planner.main(args), 0)
            self.assertIn("Select Window", output.read_text())
            output.write_text("keep me")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(planner.main(args), 2)
            self.assertEqual(output.read_text(), "keep me")

    def test_invalid_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "in.csv"
            base = ",".join(planner.FIELDS) + "\n"
            row = "a,active,2027-02-01,off,2027-02-27\n"
            for bad in (base + row * 2, base + row.replace("02-27", "02-30"),
                        base + row.replace("active", "not-enrolled-confirmed"),
                        "private-not-a-date", "x" * (planner.MAX_BYTES + 1)):
                p.write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    planner.load(p)
