"""Read-only validation of the weekly Gold export; Python standard library only.

Run from any directory with the extraction interpreter. See README_VALIDATION.md
for severity rules, assumptions, tests, and report commands. No data is repaired.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path


DEFAULT_DATA = Path(__file__).resolve().parent / "data/unified_weekly_indicators.csv"
DATE_COLUMN = "week_start_date"
COUNT_COLUMNS = ("total_events", "protests_count", "demonstrations_count", "total_articles")
TREND_COLUMNS = ("avg_trend_score", "economic_search_intensity")
NUMERIC_COLUMNS = COUNT_COLUMNS + ("avg_media_tone",) + TREND_COLUMNS
REQUIRED_COLUMNS = (DATE_COLUMN,) + NUMERIC_COLUMNS
SOURCES = {
    "ACLED": ("total_events", "protests_count", "demonstrations_count"),
    "GDELT": ("total_articles", "avg_media_tone"),
    "Google Trends": TREND_COLUMNS,
}
MISSING_TOKENS = {"", "null", "none", "na", "n/a", "nan"}
DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}(?:[ T]00:00:00(?:\.0+)?)?")


@dataclass
class Check:
    code: str
    severity: str
    message: str
    count: int = 0
    examples: list = field(default_factory=list)


@dataclass
class Report:
    dataset: str
    as_of: str
    sha256: str = ""
    row_count: int = 0
    unique_dates: int = 0
    first_date: str | None = None
    last_date: str | None = None
    checks: list[Check] = field(default_factory=list)
    calendar: dict = field(default_factory=dict)
    missing: dict = field(default_factory=dict)
    numeric: dict = field(default_factory=dict)
    coverage: dict = field(default_factory=dict)

    @property
    def exit_code(self) -> int:
        return int(any(c.severity == "CRITICAL" for c in self.checks))

    def add(self, code, severity, message, count=0, examples=()):
        self.checks.append(Check(code, severity, message, count, list(examples)))

    def check(self, code, bad, message, severity="CRITICAL"):
        self.add(code, severity if bad else "PASS", message, len(bad), bad[:8])


def parse_week(value: str) -> date:
    """Accept ISO dates and Databricks' naive midnight timestamp representation."""
    if not DATE_PATTERN.fullmatch(value):
        raise ValueError("expected ISO date or naive midnight timestamp")
    return date.fromisoformat(value[:10])


def parse_number(value: str, integer: bool) -> int | float:
    number = Decimal(value)
    if not number.is_finite():
        raise ValueError("non-finite number")
    if integer:
        if number != number.to_integral_value():
            raise ValueError("non-integral count")
        if not -(2**63) <= number <= 2**63 - 1:
            raise ValueError("count outside the Gold BIGINT domain")
        return int(number)
    result = float(number)
    if not math.isfinite(result):
        raise ValueError("number overflows float")
    return result


def validate_csv(
    path: Path,
    *,
    min_rows: int = 1,
    warning_min_weeks: int = 52,
    as_of: date | None = None,
    max_age_days: int = 28,
) -> Report:
    """Validate without changing the CSV. Counts refer to CSV records, header excluded.

    CSV row references include the header as row 1. Missing calendars are detected
    only within the observed Sunday range. IQR uses all parseable values, including
    duplicates; it is a diagnostic and never a reason to remove a record.
    """
    path = Path(path)
    today = as_of or date.today()
    report = Report(str(path.resolve()), today.isoformat())
    try:
        # Fingerprint the exact bytes, including original newline conventions.
        report.sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            header = next(reader, [])
            raw_rows = list(reader)
    except (OSError, UnicodeError, csv.Error) as exc:
        # Do not echo arbitrary file contents from parsing exceptions.
        report.add("input_readable", "CRITICAL", f"Cannot read CSV ({type(exc).__name__}).")
        return report

    report.row_count = len(raw_rows)
    report.check("required_columns", sorted(set(REQUIRED_COLUMNS) - set(header)),
                 "All eight required columns must be present.")
    report.check("duplicate_headers", [k for k, v in Counter(header).items() if v > 1],
                 "Column names must be unique.")
    extra = sorted(set(header) - set(REQUIRED_COLUMNS))
    report.check("extra_columns", extra, "Unexpected columns are not validated.", "WARNING")
    report.check("row_count", [f"{report.row_count} < {min_rows}"] if report.row_count < min_rows else [],
                 f"Rows: {report.row_count}; minimum required: {min_rows}.")
    malformed = [i for i, row in enumerate(raw_rows, 2) if len(row) != len(header)]
    report.check("record_width", malformed, "Every record must match the header width.")
    structural_checks = {"required_columns", "duplicate_headers", "record_width"}
    if not raw_rows or any(c.severity == "CRITICAL" and c.code in structural_checks for c in report.checks):
        report.add("remaining_checks", "INFO", "Value checks skipped because the CSV structure is invalid.")
        return report

    rows = [dict(zip(header, (value.strip() for value in row))) for row in raw_rows]
    dates = {}
    numbers = {column: {} for column in NUMERIC_COLUMNS}
    invalid = defaultdict(list)
    for column in REQUIRED_COLUMNS:
        missing_rows = []
        for row_number, row in enumerate(rows, 2):
            value = row[column]
            if value.casefold() in MISSING_TOKENS:
                missing_rows.append(row_number)
                continue
            try:
                if column == DATE_COLUMN:
                    dates[row_number] = parse_week(value)
                else:
                    numbers[column][row_number] = parse_number(value, column in COUNT_COLUMNS)
            except (ValueError, InvalidOperation, OverflowError):
                invalid[column].append(row_number)
        report.missing[column] = {
            "count": len(missing_rows),
            "percentage": 100 * len(missing_rows) / len(rows),
        }
        severity = "CRITICAL" if column == DATE_COLUMN or column in COUNT_COLUMNS else "WARNING"
        report.check(f"missing.{column}", missing_rows, f"Missing values in {column}.", severity)
        report.check(f"type.{column}", invalid[column],
                     f"{column}: " + ("ISO date/midnight timestamp required." if column == DATE_COLUMN
                                      else "finite " + ("signed 64-bit integer count" if column in COUNT_COLUMNS else "number") + " required."))

    # Exact parsed observations: normalize date/timestamp spelling and numeric formatting.
    # Keep every original row; grouping here is diagnostic only.
    observation_groups = defaultdict(list)
    for row_number, row in enumerate(rows, 2):
        key = tuple(dates.get(row_number, row[column]) if column == DATE_COLUMN
                    else numbers[column].get(row_number, row[column]) for column in REQUIRED_COLUMNS)
        observation_groups[key].append(row_number)
    duplicate_groups = [group for group in observation_groups.values() if len(group) > 1]
    report.add("duplicate_observations", "CRITICAL" if duplicate_groups else "PASS",
               "Duplicate observations across the eight required fields; count is excess rows.",
               sum(len(group) - 1 for group in duplicate_groups), [g[:8] for g in duplicate_groups[:8]])
    date_groups = defaultdict(list)
    for row_number, day in dates.items():
        date_groups[day].append(row_number)
    repeated_dates = [day.isoformat() for day, group in sorted(date_groups.items()) if len(group) > 1]
    report.check("duplicate_dates", repeated_dates, "Each week_start_date must occur once (count is repeated dates).")
    report.check("date_ordering", [b for a, b in zip(dates, list(dates)[1:]) if dates[b] < dates[a]],
                 "Dates must be nondecreasing; duplicates are checked separately.")
    report.check("sunday_alignment", [i for i, d in dates.items() if d.weekday() != 6],
                 "The Gold contract uses Sunday week starts.")
    report.check("future_dates", [i for i, d in dates.items() if d > today],
                 f"Dates must not be later than the as-of date {today}.")
    report.unique_dates = len(date_groups)
    report.check("history_length", [f"{report.unique_dates} < {warning_min_weeks}"]
                 if report.unique_dates < warning_min_weeks else [],
                 f"Distinct valid dates: {report.unique_dates}; advisory minimum: {warning_min_weeks}.", "WARNING")
    expected_sundays = []
    if date_groups:
        report.first_date, report.last_date = min(date_groups).isoformat(), max(date_groups).isoformat()
        sundays = sorted(d for d in date_groups if d.weekday() == 6)
        missing_weeks = []
        if sundays:
            for offset in range(0, (sundays[-1] - sundays[0]).days + 1, 7):
                day = sundays[0] + timedelta(days=offset)
                expected_sundays.append(day)
                if day not in date_groups:
                    missing_weeks.append(day.isoformat())
        report.check("missing_calendar_weeks", missing_weeks,
                     "Missing Sundays inside observed Sunday bounds; no assumptions about unobserved tails.")
        report.calendar = {"expected_weeks": len(expected_sundays), "observed_sundays": len(sundays),
                           "missing_weeks": missing_weeks}
        age = (today - max(date_groups)).days
        report.check("export_recency", [f"Latest date is {age} days old"] if age > max_age_days else [],
                     f"Advisory recency limit: {max_age_days} days; historical exports may intentionally be older.", "WARNING")

    for column, parsed in numbers.items():
        domain_issues = []
        if column in COUNT_COLUMNS:
            domain_issues = [i for i, v in parsed.items() if v < 0]
            report.check(f"negative.{column}", domain_issues,
                         f"{column} must be nonnegative.")
        if column in TREND_COLUMNS:
            domain_issues = [i for i, v in parsed.items() if not 0 <= v <= 100]
            report.check(f"range.{column}", domain_issues,
                         f"{column} must be within 0–100.")
        if column == "avg_media_tone":
            # GDELT's theoretical scale; the repository's narrower ±10 test is not a hard domain bound.
            domain_issues = [i for i, v in parsed.items() if not -100 <= v <= 100]
            report.check(f"range.{column}", domain_issues,
                         "avg_media_tone must be within −100–100.")
        values = list(parsed.values())
        summary = {"valid_numeric_rows": len(values), "zero_rows": values.count(0),
                   "min": min(values) if values else None, "max": max(values) if values else None}
        report.numeric[column] = summary
        report.check(f"constant.{column}", [column] if values and len(set(values)) == 1 else [],
                     f"{column}: constant observed values may indicate an absent signal.", "WARNING")
        if domain_issues:
            report.add(f"iqr.{column}", "INFO", "IQR skipped: repair critical domain violations first.")
            continue
        if len(values) < 4:
            report.add(f"iqr.{column}", "INFO", "IQR requires at least four parseable observations.")
            continue
        q1, _, q3 = statistics.quantiles(values, n=4, method="inclusive")
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        outliers = [i for i, v in parsed.items() if v < lower or v > upper]
        summary.update(q1=q1, q3=q3, iqr=iqr, lower_fence=lower, upper_fence=upper,
                       outlier_rows=len(outliers))
        report.check(f"iqr.{column}", outliers,
                     f"Potential outliers outside [{lower:.6g}, {upper:.6g}]; IQR={iqr:.6g}."
                     + (" Zero IQR: any value unequal to the quartiles is flagged." if iqr == 0 else "")
                     + " Review only; no observations removed.", "WARNING")

    inconsistent = []
    for i in range(2, len(rows) + 2):
        if all(i in numbers[c] for c in COUNT_COLUMNS[:3]):
            total, protests, demonstrations = (numbers[c][i] for c in COUNT_COLUMNS[:3])
            if not 0 <= protests <= demonstrations <= total:
                inconsistent.append(i)
    report.check("event_count_consistency", inconsistent,
                 "Require 0 ≤ protests_count ≤ demonstrations_count ≤ total_events; do not add overlapping subsets.")

    for source, columns in SOURCES.items():
        complete = [i for i in range(2, len(rows) + 2) if all(i in numbers[c] for c in columns)]
        covered_dates = sorted({dates[i] for i in complete if i in dates})
        covered_sundays = sum(day in covered_dates for day in expected_sundays)
        report.coverage[source] = {
            "parseable_rows": len(complete), "percentage": 100 * len(complete) / len(rows),
            "distinct_dates": len(covered_dates),
            "first_date": covered_dates[0].isoformat() if covered_dates else None,
            "last_date": covered_dates[-1].isoformat() if covered_dates else None,
            "calendar_percentage": 100 * covered_sundays / len(expected_sundays) if expected_sundays else None,
        }
        report.check(f"coverage.{source}", [i for i in range(2, len(rows) + 2) if i not in complete],
                     f"{source}: rows without all parseable source fields (presence, not upstream completeness).", "WARNING")
    report.add("source_coverage_unverified", "WARNING",
               "Export lacks per-source observation counts, ingestion timestamps and coverage flags. "
               "Zero/coalesced values cannot establish source availability. World Bank is not part of this weekly export.")
    return report


def render_report(report: Report) -> str:
    critical = sum(c.severity == "CRITICAL" for c in report.checks)
    warnings = sum(c.severity == "WARNING" for c in report.checks)
    lines = ["# Weekly Gold data validation", "",
             f"**Result: {'FAIL' if report.exit_code else 'PASS'}** — {critical} critical checks, {warnings} warning checks; exit code {report.exit_code}.",
             f"Dataset: `{report.dataset}`", f"SHA-256: `{report.sha256 or 'unavailable'}`",
             f"As of: {report.as_of}",
             f"Rows: {report.row_count}; distinct valid dates: {report.unique_dates}; range: {report.first_date} to {report.last_date}.",
             "", "No data was changed. Example numbers refer to CSV records including the header as row 1.",
             "", "## Checks", "", "| Severity | Check | Count | Details / examples (up to 8) |",
             "|---|---|---:|---|"]
    for check in report.checks:
        detail = check.message + (f" Examples: {check.examples}" if check.examples else "")
        lines.append(f"| {check.severity} | {check.code} | {check.count} | {detail.replace('|', '/')} |")
    if report.calendar:
        lines += ["", "## Calendar coverage", "",
                  f"Expected Sundays inside observed bounds: {report.calendar['expected_weeks']}; "
                  f"observed: {report.calendar['observed_sundays']}; "
                  f"missing: {len(report.calendar['missing_weeks'])}.",
                  "Missing weeks: " + (", ".join(report.calendar["missing_weeks"]) or "none") + "."]
    if report.missing:
        lines += ["", "## Missing values", "", "NaN, null, none, NA, N/A and empty cells are missing (case-insensitive). Percentages use all input rows.",
                  "", "| Column | Missing | Percentage |", "|---|---:|---:|"]
        for column, value in report.missing.items():
            lines.append(f"| {column} | {value['count']} | {value['percentage']:.2f}% |")
    if report.coverage:
        lines += ["", "## Source field coverage", "",
                  "Parseable numeric presence only; domain checks appear above. Repeated dates are not independent coverage.",
                  "Calendar presence uses distinct parseable Sundays / expected Sundays inside observed bounds.",
                  "", "| Source | Parseable rows | Row presence | Distinct dates | Calendar presence | First | Last |", "|---|---:|---:|---:|---:|---|---|"]
        for source, value in report.coverage.items():
            calendar_percentage = value["calendar_percentage"]
            calendar_text = f"{calendar_percentage:.2f}%" if calendar_percentage is not None else "not evaluated"
            lines.append(f"| {source} | {value['parseable_rows']} | {value['percentage']:.2f}% | {value['distinct_dates']} | {calendar_text} | {value['first_date']} | {value['last_date']} |")
    if report.numeric:
        lines += ["", "## Numeric profile and IQR", "",
                  "Inclusive linear quartiles; fences Q1 − 1.5×IQR and Q3 + 1.5×IQR. All parseable rows, including duplicates, are retained in these diagnostics. Duplicates may bias quartiles; rerun after upstream repairs.",
                  "", "| Column | Numeric rows | Zeros | Min | Max | IQR outlier rows |", "|---|---:|---:|---:|---:|---:|"]
        for column, value in report.numeric.items():
            lines.append(f"| {column} | {value['valid_numeric_rows']} | {value['zero_rows']} | {value['min']} | {value['max']} | {value.get('outlier_rows', 'not evaluated')} |")
    return "\n".join(lines) + "\n"


def positive_int(value):
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", nargs="?", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--min-rows", type=positive_int, default=1, help="Critical minimum (default: 1).")
    parser.add_argument("--warning-min-weeks", type=positive_int, default=52, help="Advisory minimum distinct dates (default: 52).")
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today(), help="YYYY-MM-DD; default: local today.")
    parser.add_argument("--max-age-days", type=positive_int, default=28, help="Recency warning threshold (default: 28).")
    parser.add_argument("--report", type=Path, help="Optional Markdown output; stdout always contains the report.")
    parser.add_argument("--json-report", type=Path, help="Optional machine-readable output with exit_code.")
    args = parser.parse_args(argv)
    outputs = [p.resolve() for p in (args.report, args.json_report) if p is not None]
    if args.dataset.resolve() in outputs or len(outputs) != len(set(outputs)):
        parser.error("Report paths must differ from the dataset and from each other.")
    report = validate_csv(args.dataset, min_rows=args.min_rows, warning_min_weeks=args.warning_min_weeks,
                          as_of=args.as_of, max_age_days=args.max_age_days)
    rendered = render_report(report)
    print(rendered, end="")
    try:
        for path, content in ((args.report, rendered),
                              (args.json_report, json.dumps({**asdict(report), "exit_code": report.exit_code}, indent=2) + "\n")):
            if path is not None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
    except OSError as exc:
        print(f"CRITICAL: Could not write report ({type(exc).__name__}).")
        return 1
    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
