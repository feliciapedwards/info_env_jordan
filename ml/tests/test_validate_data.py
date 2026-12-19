"""Synthetic fixtures only: no network, .env, or production dataset access."""

import contextlib
import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from ml.validate_data import REQUIRED_COLUMNS, main, parse_number, validate_csv


class ValidateDataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "synthetic.csv"
        self.rows = [
            {
                "week_start_date": str(date(2025, 1, 5) + timedelta(weeks=i)),
                "total_events": str(10 + i),
                "protests_count": str(5 + i),
                "demonstrations_count": str(7 + i),
                "total_articles": str(100 + i),
                "avg_media_tone": str(-1 + i / 10),
                "avg_trend_score": str(20 + i),
                "economic_search_intensity": str(10 + i),
            }
            for i in range(8)
        ]

    def write(self, columns=REQUIRED_COLUMNS):
        with self.path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(self.rows)

    def validate(self, **kwargs):
        self.write()
        return validate_csv(self.path, as_of=date(2025, 3, 1), warning_min_weeks=8, **kwargs)

    def check(self, report, code):
        return next(c for c in report.checks if c.code == code)

    def test_valid_data_and_input_unchanged(self):
        self.write()
        before = self.path.read_bytes()
        report = validate_csv(self.path, as_of=date(2025, 3, 1), warning_min_weeks=8)
        self.assertEqual(report.exit_code, 0)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(report.unique_dates, 8)
        self.assertEqual(len(report.sha256), 64)
        self.assertEqual(self.check(report, "source_coverage_unverified").severity, "WARNING")

    def test_required_column(self):
        self.write(REQUIRED_COLUMNS[:-1])
        report = validate_csv(self.path)
        self.assertEqual(report.exit_code, 1)
        self.assertIn("economic_search_intensity", self.check(report, "required_columns").examples)

    def test_empty_and_header_only(self):
        self.path.write_text("")
        self.assertEqual(validate_csv(self.path).exit_code, 1)
        self.rows = []
        self.assertEqual(self.validate().exit_code, 1)

    def test_configurable_row_count_and_short_history(self):
        report = self.validate(min_rows=9)
        self.assertEqual(self.check(report, "row_count").severity, "CRITICAL")
        self.assertEqual(self.check(report, "event_count_consistency").severity, "PASS")
        self.rows = self.rows[:2]
        report = self.validate()
        self.assertEqual(self.check(report, "history_length").severity, "WARNING")
        self.assertEqual(report.exit_code, 0)

    def test_missing_file(self):
        report = validate_csv(self.path)
        self.assertEqual(self.check(report, "input_readable").severity, "CRITICAL")

    def test_bad_headers_and_record_width(self):
        self.path.write_text(",".join(REQUIRED_COLUMNS + ("total_events",)) + "\n")
        self.assertEqual(self.check(validate_csv(self.path), "duplicate_headers").severity, "CRITICAL")
        self.write()
        with self.path.open("a") as handle:
            handle.write("bad,row\n")
        self.assertEqual(self.check(validate_csv(self.path), "record_width").severity, "CRITICAL")

    def test_malformed_csv(self):
        self.path.write_text('"unterminated')
        self.assertEqual(self.check(validate_csv(self.path), "input_readable").severity, "CRITICAL")

    def test_extra_columns_warn_only(self):
        self.write(REQUIRED_COLUMNS + ("unused",))
        report = validate_csv(self.path, as_of=date(2025, 3, 1))
        self.assertEqual(report.exit_code, 0)
        self.assertEqual(self.check(report, "extra_columns").severity, "WARNING")

    def test_databricks_timestamps_and_date_alias_duplicates(self):
        self.rows[0]["week_start_date"] += " 00:00:00"
        self.assertEqual(self.validate().exit_code, 0)
        self.rows.insert(1, {**self.rows[0], "week_start_date": "2025-01-05"})
        report = self.validate()
        self.assertEqual(self.check(report, "duplicate_dates").count, 1)
        self.assertEqual(self.check(report, "duplicate_observations").count, 1)

    def test_invalid_dates_and_nonmidnight(self):
        for value in ("2025-02-30", "01/05/2025", "2025-01-05 12:00:00", "2025-01-05T00:00:00Z"):
            with self.subTest(value=value):
                self.rows[0]["week_start_date"] = value
                self.assertEqual(self.check(self.validate(), "type.week_start_date").severity, "CRITICAL")

    def test_non_sunday_and_future_dates(self):
        self.rows[0]["week_start_date"] = "2025-01-06"
        self.rows[-1]["week_start_date"] = "2025-03-09"
        report = self.validate()
        self.assertEqual(self.check(report, "sunday_alignment").count, 1)
        self.assertEqual(self.check(report, "future_dates").count, 1)

    def test_last_representable_sunday_does_not_overflow(self):
        self.rows = [self.rows[0]]
        self.rows[0]["week_start_date"] = "9999-12-26"
        report = self.validate()
        self.assertEqual(self.check(report, "future_dates").severity, "CRITICAL")
        self.assertEqual(report.calendar["expected_weeks"], 1)

    def test_duplicate_observations_and_conflicting_dates(self):
        self.rows.insert(1, dict(self.rows[0]))
        self.rows[2]["week_start_date"] = self.rows[0]["week_start_date"]
        report = self.validate()
        self.assertEqual(self.check(report, "duplicate_observations").count, 1)
        self.assertEqual(self.check(report, "duplicate_dates").count, 1)
        self.assertEqual(report.exit_code, 1)

    def test_missing_calendar_weeks(self):
        del self.rows[2:4]
        report = self.validate()
        self.assertEqual(self.check(report, "missing_calendar_weeks").count, 2)
        self.assertEqual(self.check(report, "missing_calendar_weeks").examples,
                         ["2025-01-19", "2025-01-26"])
        self.assertEqual(report.calendar["expected_weeks"], 8)
        self.assertEqual(report.coverage["ACLED"]["calendar_percentage"], 75)

    def test_out_of_order_dates(self):
        self.rows[0], self.rows[1] = self.rows[1], self.rows[0]
        self.assertEqual(self.check(self.validate(), "date_ordering").count, 1)

    def test_missing_counts_are_critical_and_percentage_is_correct(self):
        self.rows[0]["total_events"] = ""
        report = self.validate()
        self.assertEqual(report.exit_code, 1)
        self.assertEqual(report.missing["total_events"], {"count": 1, "percentage": 12.5})

    def test_missing_optional_source_values_warn_and_reduce_coverage(self):
        self.rows[0]["avg_media_tone"] = " NULL "
        self.rows[1]["avg_trend_score"] = "NaN"
        report = self.validate()
        self.assertEqual(report.exit_code, 0)
        self.assertEqual(report.coverage["GDELT"]["parseable_rows"], 7)
        self.assertEqual(report.coverage["Google Trends"]["percentage"], 87.5)
        self.assertEqual(self.check(report, "missing.avg_trend_score").severity, "WARNING")

    def test_non_numeric_infinity_and_fractional_counts(self):
        for column, value in (("total_events", "10.5"), ("total_articles", "infinity"),
                              ("avg_trend_score", "abc"), ("avg_media_tone", "-inf"),
                              ("avg_media_tone", "1e999"), ("total_events", "1e999")):
            with self.subTest(column=column, value=value):
                original = self.rows[0][column]
                self.rows[0][column] = value
                self.assertEqual(self.check(self.validate(), f"type.{column}").severity, "CRITICAL")
                self.rows[0][column] = original

    def test_integer_counts_do_not_lose_precision(self):
        self.assertEqual(parse_number("9007199254740993", True), 9007199254740993)
        self.assertEqual(parse_number("3.0", True), 3)

    def test_extreme_finite_values_report_errors_without_crashing(self):
        self.rows[0]["avg_media_tone"] = "1e308"
        self.rows[0]["total_events"] = str(2**63)
        report = self.validate()
        self.assertEqual(report.exit_code, 1)
        self.assertEqual(self.check(report, "range.avg_media_tone").severity, "CRITICAL")
        self.assertEqual(self.check(report, "type.total_events").severity, "CRITICAL")
        self.assertEqual(self.check(report, "iqr.avg_media_tone").severity, "INFO")

    def test_negative_counts(self):
        for column in ("total_events", "protests_count", "demonstrations_count", "total_articles"):
            with self.subTest(column=column):
                original = self.rows[0][column]
                self.rows[0][column] = "-1"
                self.assertEqual(self.check(self.validate(), f"negative.{column}").severity, "CRITICAL")
                self.rows[0][column] = original

    def test_trends_bounds_and_legitimate_zeros(self):
        self.rows[0]["avg_trend_score"] = "-0.1"
        self.rows[1]["economic_search_intensity"] = "100.1"
        report = self.validate()
        for column in ("avg_trend_score", "economic_search_intensity"):
            self.assertEqual(self.check(report, f"range.{column}").severity, "CRITICAL")
        self.rows[0]["avg_trend_score"] = "0"
        self.rows[1]["economic_search_intensity"] = "100"
        self.rows[0]["total_events"] = "0"
        self.rows[0]["protests_count"] = "0"
        self.rows[0]["demonstrations_count"] = "0"
        self.assertEqual(self.validate().exit_code, 0)

    def test_media_tone_bounds(self):
        self.rows[0]["avg_media_tone"] = "-100"
        self.assertEqual(self.validate().exit_code, 0)
        self.rows[0]["avg_media_tone"] = "-100.1"
        self.assertEqual(self.check(self.validate(), "range.avg_media_tone").severity, "CRITICAL")

    def test_event_hierarchy(self):
        for column, value in (("protests_count", "8"), ("demonstrations_count", "11")):
            with self.subTest(column=column):
                original = self.rows[0][column]
                self.rows[0][column] = value
                self.assertEqual(self.check(self.validate(), "event_count_consistency").count, 1)
                self.rows[0][column] = original
        self.rows[0]["protests_count"] = "7"  # Overlapping subsets must not be summed.
        self.assertEqual(self.check(self.validate(), "event_count_consistency").count, 0)

    def test_iqr_known_quartiles_warning_only(self):
        for row, value in zip(self.rows, [1, 2, 3, 4, 5, 6, 7, 100]):
            row["total_articles"] = str(value)
        report = self.validate()
        self.assertEqual(report.exit_code, 0)
        profile = report.numeric["total_articles"]
        self.assertEqual((profile["q1"], profile["q3"]), (2.75, 6.25))
        self.assertEqual(profile["upper_fence"], 11.5)
        self.assertEqual(self.check(report, "iqr.total_articles").count, 1)

    def test_zero_iqr_and_constant_signal(self):
        for row in self.rows:
            row["economic_search_intensity"] = "0"
            row["total_articles"] = "1"
        self.rows[-1]["total_articles"] = "2"
        report = self.validate()
        self.assertEqual(self.check(report, "iqr.total_articles").count, 1)
        self.assertEqual(self.check(report, "constant.economic_search_intensity").severity, "WARNING")
        self.assertEqual(report.coverage["Google Trends"]["percentage"], 100)
        self.assertEqual(report.numeric["economic_search_intensity"]["zero_rows"], 8)

    def test_recency_warns_without_failing_historical_data(self):
        self.write()
        report = validate_csv(self.path, as_of=date(2026, 12, 13))
        self.assertEqual(self.check(report, "export_recency").severity, "WARNING")
        self.assertEqual(report.exit_code, 0)

    def test_cli_reports_exit_status_and_no_input_changes(self):
        self.rows.insert(1, dict(self.rows[0]))
        self.write()
        before = self.path.read_bytes()
        markdown = self.path.with_suffix(".md")
        machine = self.path.with_suffix(".json")
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = main([str(self.path), "--as-of", "2025-03-01", "--report", str(markdown),
                         "--json-report", str(machine)])
        self.assertEqual(code, 1)
        self.assertIn("**Result: FAIL**", output.getvalue())
        self.assertIn("## Missing values", markdown.read_text())
        self.assertEqual(json.loads(machine.read_text())["exit_code"], 1)
        self.assertEqual(self.path.read_bytes(), before)

    def test_cli_cannot_overwrite_input_or_collide_outputs(self):
        self.write()
        before = self.path.read_bytes()
        for args in ([str(self.path), "--report", str(self.path)],
                     [str(self.path), "--report", "same.md", "--json-report", "same.md"]):
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    main(args)
                self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.path.read_bytes(), before)

    def test_cli_runs_from_another_directory_and_returns_nonzero(self):
        self.rows[0]["total_events"] = "-1"
        self.write()
        script = Path(__file__).resolve().parents[1] / "validate_data.py"
        result = subprocess.run([sys.executable, "-B", str(script), str(self.path), "--as-of", "2025-03-01"],
                                cwd=self.temp.name, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("negative.total_events", result.stdout)

    def test_cli_warning_only_returns_zero(self):
        self.write()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.path), "--as-of", "2025-03-01"]), 0)

    def test_report_write_error_returns_nonzero(self):
        self.write()
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([str(self.path), "--as-of", "2025-03-01",
                                   "--report", self.temp.name]), 1)
        self.assertIn("Could not write report", output.getvalue())


if __name__ == "__main__":
    unittest.main()
