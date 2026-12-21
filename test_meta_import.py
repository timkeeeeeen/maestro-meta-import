import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from meta_import import COLUMNS, convert, unique_keys

HERE = Path(__file__).resolve().parent


class ExportTest(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((HERE / "example.json").read_text())["data"]

    def run_import(self, **kwargs):
        return convert(self.rows, "ads.json", "lead", **kwargs)

    def test_metrics(self):
        row = self.run_import()[0]
        self.assertEqual(set(row), set(COLUMNS))
        self.assertEqual(row["platform_attributed_actions"], "32")
        self.assertEqual(row["spend"], "2400.00")
        self.assertEqual(row["link_clicks"], "800")

    def test_duplicate(self):
        self.rows.append(self.rows[0])
        with self.assertRaisesRegex(ValueError, "row 3: duplicate"):
            self.run_import()

    def test_mixed_scope(self):
        for key, value in (("account_id", "other"), ("date_start", "2026-08-02"),
                           ("account_currency", "GBP")):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "mixed"):
                convert([self.rows[0], {**self.rows[1], key: value}], "f", "lead")

    def test_incomplete(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            convert({"data": self.rows, "paging": {"next": "next"}}, "f", "lead")

    def test_breakdown(self):
        self.rows[1]["gender"] = "sample"
        with self.assertRaisesRegex(ValueError, "breakdowns"):
            self.run_import()

    def test_counts(self):
        for key, value in (("spend", "-2"), ("spend", "NaN"), ("impressions", "3.5"),
                           ("inline_link_clicks", "90000"), ("impressions", None)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                convert([{**self.rows[0], key: value}], "f", "lead")

    def test_omitted_action(self):
        self.rows[0]["actions"].pop()
        with self.assertRaises(ValueError):
            self.run_import()
        self.assertEqual(self.run_import(missing_zero=True)[0]["platform_attributed_actions"], "0")
        del self.rows[0]["actions"]
        with self.assertRaises(ValueError):
            self.run_import(missing_zero=True)

    def test_repeated_action(self):
        self.rows[0]["actions"].append({"action_type": "lead", "value": "3"})
        with self.assertRaises(ValueError):
            self.run_import(missing_zero=True)

    def test_labels(self):
        for name in ("=1+2", "  @unsafe", "TBD", "", "unknown"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                convert([{**self.rows[0], "ad_name": name}], "f", "lead")

    def test_window(self):
        for stop in ("2026-02-29", "2026-07-31", "20260831"):
            with self.subTest(stop=stop), self.assertRaises(ValueError):
                convert([{**self.rows[0], "date_stop": stop}], "f", "lead")

    def test_json(self):
        with self.assertRaises(ValueError):
            json.loads('{"id":"1","id":"2"}', object_pairs_hook=unique_keys)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.json"
            output = Path(tmp) / "result.csv"
            args = [sys.executable, str(HERE / "meta_import.py"), str(path),
                    "--action", "lead", "--out", str(output)]
            path.write_text(json.dumps(self.rows * 2))
            self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
            self.assertFalse(output.exists())
            self.rows[0]["ad_name"] = 'Call, "book" — été'
            path.write_text(json.dumps(self.rows), encoding="utf-8-sig")
            subprocess.run(args, capture_output=True, check=True)
            with output.open(encoding="utf-8", newline="") as handle:
                self.assertEqual(next(csv.DictReader(handle))["ad_name"], self.rows[0]["ad_name"])
            before = output.read_bytes()
            self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
            self.assertEqual(before, output.read_bytes())


if __name__ == "__main__":
    unittest.main()
