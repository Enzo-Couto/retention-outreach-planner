# Retention Outreach Planner

A small Python pseudoautomation that turns customer activity signals into a prioritized CSV queue for a person to review.

> **Portfolio demo:** all records are fictional. This project runs in dry-run mode only: it does not send messages, contact customers, or connect to external systems.

## Workflow

1. Read a CSV containing activity, payment, revenue, and contact-consent fields.
2. Validate required columns, values, and duplicate IDs.
3. Apply explicit, reviewable rules to recommend a next action.
4. Sort the queue by priority and export a CSV for human review.

| Rule | Priority | Suggested action |
| --- | --- | --- |
| No consent to contact | Suppressed | Do not contact |
| Two or more failed payments | High | Payment assistance |
| At least 30 inactive days | Medium | Re-engagement |
| No immediate signal | Low | Monitor |

Consent is checked first. The output is a recommendation only; a human must review it before any real-world action.

## Requirements

- Python 3.10 or newer
- No third-party packages

## Run the dry run

```bash
python automation.py
```

Customize the input and output paths:

```bash
python automation.py --input data/customers.csv --output output/action_queue.csv
```

The repository includes GitHub Actions smoke checks that run the sample workflow on pushes and pull requests.

## Tests

```bash
python -m unittest
```

The GitHub Actions workflow runs these tests and the sample dry run on every push and pull request.

## Example output

```text
Dry run complete: 5 records queued in output/action_queue.csv.
Priority counts: HIGH=2, MEDIUM=1, LOW=1, SUPPRESSED=1
```

## Project structure

```text
.
├── .github/workflows/ci.yml
├── automation.py
├── data/
│   └── customers.csv
├── output/                 # generated locally
└── tests/
    └── test_automation.py
```

Use synthetic or appropriately authorized data only. This is an educational portfolio example, not a production retention system.

## License

MIT
