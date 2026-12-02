"""Build a human-reviewed retention action queue from a synthetic CSV file."""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable

REQUIRED_FIELDS = {
    "customer_id",
    "days_since_activity",
    "failed_payments",
    "monthly_revenue",
    "consent_to_contact",
}
OUTPUT_FIELDS = (
    "customer_id",
    "priority",
    "recommended_action",
    "reason",
    "monthly_revenue",
)
PRIORITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "SUPPRESSED": 3}


def read_customers(source: Path) -> list[dict[str, str]]:
    with source.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED_FIELDS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")
        return list(reader)


def _non_negative_int(value: str, field: str, customer_id: str) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be an integer for {customer_id}") from exc
    if result < 0:
        raise ValueError(f"{field} cannot be negative for {customer_id}")
    return result


def prioritize(records: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    queue: list[dict[str, str]] = []
    seen_ids: set[str] = set()

    for row in records:
        customer_id = (row.get("customer_id") or "").strip()
        if not customer_id:
            raise ValueError("customer_id cannot be empty")
        if customer_id in seen_ids:
            raise ValueError(f"Duplicate customer_id: {customer_id}")
        seen_ids.add(customer_id)

        inactive_days = _non_negative_int(
            row.get("days_since_activity", ""), "days_since_activity", customer_id
        )
        failed_payments = _non_negative_int(
            row.get("failed_payments", ""), "failed_payments", customer_id
        )
        consent = (row.get("consent_to_contact") or "").strip().lower()
        if consent not in {"true", "false"}:
            raise ValueError(f"consent_to_contact must be true or false for {customer_id}")

        revenue = (row.get("monthly_revenue") or "").strip()
        try:
            revenue_value = Decimal(revenue)
        except InvalidOperation as exc:
            raise ValueError(f"monthly_revenue must be numeric for {customer_id}") from exc
        if not revenue_value.is_finite():
            raise ValueError(f"monthly_revenue must be finite for {customer_id}")
        if revenue_value < 0:
            raise ValueError(f"monthly_revenue cannot be negative for {customer_id}")

        if consent == "false":
            priority, action, reason = (
                "SUPPRESSED",
                "DO_NOT_CONTACT",
                "No contact consent; exclude from outreach.",
            )
        elif failed_payments >= 2:
            priority, action, reason = (
                "HIGH",
                "PAYMENT_ASSISTANCE",
                f"{failed_payments} failed payments require human review.",
            )
        elif inactive_days >= 30:
            priority, action, reason = (
                "MEDIUM",
                "RE_ENGAGEMENT",
                f"No activity for {inactive_days} days.",
            )
        else:
            priority, action, reason = (
                "LOW",
                "MONITOR",
                "No immediate retention signal.",
            )

        queue.append({
            "customer_id": customer_id,
            "priority": priority,
            "recommended_action": action,
            "reason": reason,
            "monthly_revenue": f"{revenue_value:.2f}",
            "_sort": str(PRIORITY_ORDER[priority]),
            "_risk": str(-failed_payments),
            "_inactive": str(-inactive_days),
        })

    queue.sort(key=lambda item: (
        int(item["_sort"]), int(item["_risk"]), int(item["_inactive"]), item["customer_id"]
    ))
    return [{field: row[field] for field in OUTPUT_FIELDS} for row in queue]


def write_queue(rows: list[dict[str, str]], destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a dry-run retention queue for human review."
    )
    parser.add_argument("--input", type=Path, default=Path("data/customers.csv"))
    parser.add_argument("--output", type=Path, default=Path("output/action_queue.csv"))
    args = parser.parse_args()

    queue = prioritize(read_customers(args.input))
    write_queue(queue, args.output)
    counts: dict[str, int] = {}
    for row in queue:
        counts[row["priority"]] = counts.get(row["priority"], 0) + 1
    print(f"Dry run complete: {len(queue)} records queued in {args.output}.")
    print("Priority counts: " + ", ".join(f"{key}={value}" for key, value in sorted(counts.items())))


if __name__ == "__main__":
    main()
