from pathlib import Path
import csv
from collections import defaultdict

BASE_DIR = Path(__file__).resolve().parent
OUTPUTS_DIR = BASE_DIR / "outputs"

RULE_PREFIXES = {
    "RG_": "Governance",
    "RC_": "Compliance",
    "RA_": "Audit",
    "RE_": "Escalation",
    "RW_": "Workflow",
    "RR_": "Resource"
}

def detect_category(rule_code: str) -> str:
    for prefix, label in RULE_PREFIXES.items():
        if rule_code.startswith(prefix):
            return label
    return "Other"

def analyze_dataset(dataset_dir: Path):
    trace_file = dataset_dir / "traceability.csv"
    if not trace_file.exists():
        return None

    counts = defaultdict(int)
    total_rules = 0

    with trace_file.open(encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rule = row["rule"]
            if rule.startswith(tuple(RULE_PREFIXES.keys())):
                category = detect_category(rule)
                counts[category] += 1
                total_rules += 1

    return total_rules, counts

def main():
    results = []

    for dataset_dir in OUTPUTS_DIR.iterdir():
        if not dataset_dir.is_dir():
            continue

        analysis = analyze_dataset(dataset_dir)
        if analysis is None:
            continue

        total_rules, counts = analysis

        results.append({
            "dataset": dataset_dir.name,
            "total_rule_based": total_rules,
            "Governance": counts["Governance"],
            "Compliance": counts["Compliance"],
            "Audit": counts["Audit"],
            "Escalation": counts["Escalation"],
            "Workflow": counts["Workflow"],
            "Resource": counts["Resource"]
        })

    print("\nRule Category Breakdown\n")
    print("Dataset | Total | Governance | Compliance | Audit | Escalation | Workflow | Resource")
    print("-" * 85)

    for r in sorted(results, key=lambda x: x["dataset"]):
        print(f"{r['dataset']:8} | {r['total_rule_based']:5} | "
              f"{r['Governance']:10} | {r['Compliance']:10} | "
              f"{r['Audit']:5} | {r['Escalation']:10} | "
              f"{r['Workflow']:8} | {r['Resource']:8}")

if __name__ == "__main__":
    main()