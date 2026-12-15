"""Tests for the retention outreach queue. Run with: python -m unittest"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import automation

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "customers.csv"


def make_row(customer_id: str = "c-1", **overrides: str) -> dict[str, str]:
    row = {
        "customer_id": customer_id,
        "days_since_activity": "5",
        "failed_payments": "0",
        "monthly_revenue": "49.9",
        "consent_to_contact": "true",
    }
    row.update(overrides)
    return row


class PrioritizeTests(unittest.TestCase):
    def test_sample_queue_order(self) -> None:
        queue = automation.prioritize(automation.read_customers(SAMPLE))
        self.assertEqual(
            [(row["customer_id"], row["priority"]) for row in queue],
            [
                ("demo-003", "HIGH"),
                ("demo-005", "HIGH"),
                ("demo-002", "MEDIUM"),
                ("demo-001", "LOW"),
                ("demo-004", "SUPPRESSED"),
            ],
        )

    def test_missing_consent_suppresses_even_high_risk_customers(self) -> None:
        [row] = automation.prioritize([make_row(failed_payments="5", consent_to_contact=" FALSE ")])
        self.assertEqual((row["priority"], row["recommended_action"]), ("SUPPRESSED", "DO_NOT_CONTACT"))

    def test_thresholds(self) -> None:
        cases = [
            (make_row(failed_payments="2"), "HIGH"),
            (make_row(failed_payments="1", days_since_activity="30"), "MEDIUM"),
            (make_row(days_since_activity="29"), "LOW"),
        ]
        for row, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(automation.prioritize([row])[0]["priority"], expected)

    def test_ties_break_by_risk_then_inactivity_then_id(self) -> None:
        queue = automation.prioritize([
            make_row("c-b", days_since_activity="40"),
            make_row("c-a", days_since_activity="40"),
            make_row("c-c", days_since_activity="90"),
        ])
        self.assertEqual([row["customer_id"] for row in queue], ["c-c", "c-a", "c-b"])

    def test_output_has_only_public_fields_and_formatted_revenue(self) -> None:
        [row] = automation.prioritize([make_row(monthly_revenue="49.9")])
        self.assertEqual(tuple(row), automation.OUTPUT_FIELDS)
        self.assertEqual(row["monthly_revenue"], "49.90")

    def test_invalid_rows_raise_clear_errors(self) -> None:
        cases = {
            "customer_id cannot be empty": [make_row(" ")],
            "Duplicate customer_id": [make_row(), make_row()],
            "days_since_activity must be an integer": [make_row(days_since_activity="soon")],
            "failed_payments cannot be negative": [make_row(failed_payments="-1")],
            "consent_to_contact must be true or false": [make_row(consent_to_contact="yes")],
            "monthly_revenue must be numeric": [make_row(monthly_revenue="abc")],
            "monthly_revenue must be finite": [make_row(monthly_revenue="NaN")],
            "monthly_revenue cannot be negative": [make_row(monthly_revenue="-1")],
        }
        for message, rows in cases.items():
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                automation.prioritize(rows)


class FileTests(unittest.TestCase):
    def test_missing_columns_raise(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "bad.csv"
            source.write_text("customer_id\nc-1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Missing required columns"):
                automation.read_customers(source)

    def test_write_queue_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "nested" / "queue.csv"
            automation.write_queue(automation.prioritize([make_row()]), output)
            self.assertEqual(
                output.read_text(encoding="utf-8").splitlines()[0],
                ",".join(automation.OUTPUT_FIELDS),
            )


if __name__ == "__main__":
    unittest.main()
