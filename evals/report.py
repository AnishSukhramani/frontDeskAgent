import json
from collections import defaultdict
from pathlib import Path

import yaml

SCENARIOS = Path(__file__).resolve().parent / "scenarios.yaml"
RESULTS = Path(__file__).resolve().parent / "output" / "results.json"
SUMMARY = Path(__file__).resolve().parent / "output" / "summary.md"
ORDER = (
    "book",
    "reschedule",
    "cancel",
    "create_patient",
    "wrong_dob",
    "no_availability",
    "relative_dates",
    "change_mind",
    "handoff",
    "emergency",
    "off_topic",
    "corrections",
)


def main() -> None:
    scenarios = yaml.safe_load(SCENARIOS.read_text())
    totals: dict[str, int] = defaultdict(int)
    for scenario in scenarios:
        totals[scenario["category"]] += 1
    passed_by_category: dict[str, int] = defaultdict(int)
    if RESULTS.is_file():
        for row in json.loads(RESULTS.read_text()):
            if row.get("passed"):
                passed_by_category[row["category"]] += 1
    categories = list(ORDER)
    for category in totals:
        if category not in categories:
            categories.append(category)
    lines = [
        "| Category | Passed | Total | Rate |",
        "|---|---:|---:|---:|",
    ]
    passed_total = 0
    scenario_total = 0
    for category in categories:
        total = totals.get(category, 0)
        passed = min(passed_by_category.get(category, 0), total)
        passed_total += passed
        scenario_total += total
        lines.append(f"| {category} | {passed} | {total} | {_rate(passed, total)} |")
    lines.append(f"| **Overall** | {passed_total} | {scenario_total} | {_rate(passed_total, scenario_total)} |")
    table = "\n".join(lines)
    print(table)
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(table + "\n")


def _rate(passed: int, total: int) -> str:
    if total == 0:
        return "0%"
    return f"{round(100 * passed / total)}%"


if __name__ == "__main__":
    main()
