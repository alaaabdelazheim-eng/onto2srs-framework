from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path
from typing import Dict, List, Tuple

# Import the existing pipeline runner
from .run_pipeline import run as run_single  # run(dataset_arg: str) -> None


RULE_PREFIXES = ("RG_", "RW_", "RR_", "RC_", "RA_", "RE_")
REQ_LINE_RE = re.compile(r"^(FR-\d{3})\s+\[([^\]]+)\]:\s+(.*)$")


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _read_traceability(trace_path: Path) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    with trace_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # expected columns: requirement_id, source, rule
            rows.append(
                {
                    "requirement_id": row.get("requirement_id", "").strip(),
                    "source": row.get("source", "").strip(),
                    "rule": row.get("rule", "").strip(),
                }
            )
    return rows


def _read_generated_srs_lines(srs_path: Path) -> Dict[str, str]:
    """
    Parse generated_srs.txt lines into {requirement_id: full_line}.
    Works with both baseline flat format and the new sectioned format.
    """
    mapping: Dict[str, str] = {}
    for line in srs_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        m = REQ_LINE_RE.match(line)
        if m:
            rid = m.group(1)
            mapping[rid] = line
    return mapping


def _extract_rule_based(
    trace_rows: List[Dict[str, str]],
    srs_map: Dict[str, str],
) -> Tuple[List[Dict[str, str]], Dict[str, int]]:
    """
    Returns:
      - list of rule-based requirements with rid, rule, source, line
      - counts by rule prefix (RG/RW/RR/RC/RA/RE)
    """
    rule_reqs: List[Dict[str, str]] = []
    prefix_counts: Dict[str, int] = {p: 0 for p in RULE_PREFIXES}

    for row in trace_rows:
        rid = row["requirement_id"]
        rule = row["rule"]
        if rule.startswith(RULE_PREFIXES):
            # count by prefix bucket
            for p in RULE_PREFIXES:
                if rule.startswith(p):
                    prefix_counts[p] += 1
                    break

            rule_reqs.append(
                {
                    "requirement_id": rid,
                    "rule": rule,
                    "source": row["source"],
                    "line": srs_map.get(rid, ""),  # line from generated_srs.txt if found
                }
            )

    # stable ordering by requirement_id
    rule_reqs.sort(key=lambda x: x["requirement_id"])
    return rule_reqs, prefix_counts


def _write_rule_outputs(out_dir: Path, rule_reqs: List[Dict[str, str]]) -> None:
    """
    Writes:
      - rule_based_requirements.txt
      - rule_based_traceability.csv
    """
    out_dir.mkdir(parents=True, exist_ok=True)

    txt_path = out_dir / "rule_based_requirements.txt"
    csv_path = out_dir / "rule_based_traceability.csv"

    # text
    lines: List[str] = []
    lines.append("Rule-Based Functional Requirements")
    lines.append("")
    if not rule_reqs:
        lines.append("No rule-based requirements were generated for this dataset.")
    else:
        for r in rule_reqs:
            # prefer the generated SRS line; fallback if not present
            if r["line"]:
                lines.append(f"{r['line']}  (Rule: {r['rule']})")
            else:
                lines.append(f"{r['requirement_id']}: (Rule: {r['rule']})  Source: {r['source']}")
    txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # csv
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["requirement_id", "rule", "source"])
        writer.writeheader()
        for r in rule_reqs:
            writer.writerow(
                {"requirement_id": r["requirement_id"], "rule": r["rule"], "source": r["source"]}
            )


def _write_batch_summary(summary_path: Path, rows: List[Dict[str, str]]) -> None:
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys()) if rows else [
        "dataset",
        "total_requirements",
        "rule_based_requirements",
        "baseline_requirements",
        "RG_",
        "RW_",
        "RR_",
        "RC_",
        "RA_",
        "RE_",
    ]
    with summary_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def _infer_existing_datasets() -> List[str]:
    """
    Infer datasets to run by scanning datasets/*/model.json and reading dataset_id.
    Returns list like ["DS1","DS2",...]
    """
    base = _project_root()
    datasets_dir = base / "datasets"
    found: List[str] = []
    for model_json in datasets_dir.glob("*/model.json"):
        try:
            import json
            data = json.loads(model_json.read_text(encoding="utf-8"))
            dsid = str(data.get("dataset_id", "")).strip()
            if dsid:
                found.append(dsid)
        except Exception:
            continue
    # unique + stable order by DS number if possible
    found = sorted(set(found), key=lambda x: (len(x), x))
    return found


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Batch runner for Onto2SRS: runs datasets, extracts rule-based requirements, produces summary."
    )
    parser.add_argument(
        "datasets",
        nargs="*",
        help="Dataset IDs to run (e.g., DS2 DS3 DS4). If omitted, auto-detect from datasets/*/model.json.",
    )
    args = parser.parse_args()

    base = _project_root()
    outputs_dir = base / "outputs"

    datasets: List[str] = args.datasets if args.datasets else _infer_existing_datasets()
    if not datasets:
        raise SystemExit("No datasets found. Provide dataset IDs (e.g., DS2 DS3) or create datasets/*/model.json files.")

    summary_rows: List[Dict[str, str]] = []

    for ds in datasets:
        print(f"\n==============================")
        print(f"Running dataset: {ds}")
        run_single(ds)

        out_dir = outputs_dir / ds
        trace_path = out_dir / "traceability.csv"
        srs_path = out_dir / "generated_srs.txt"

        if not trace_path.exists():
            print(f"[WARN] Missing traceability.csv for {ds}: {trace_path}")
            continue
        if not srs_path.exists():
            print(f"[WARN] Missing generated_srs.txt for {ds}: {srs_path}")
            continue

        trace_rows = _read_traceability(trace_path)
        srs_map = _read_generated_srs_lines(srs_path)

        rule_reqs, prefix_counts = _extract_rule_based(trace_rows, srs_map)
        _write_rule_outputs(out_dir, rule_reqs)

        total_reqs = len({r["requirement_id"] for r in trace_rows if r["requirement_id"]})
        rule_based_count = len(rule_reqs)
        baseline_count = max(total_reqs - rule_based_count, 0)

        summary_rows.append(
            {
                "dataset": ds,
                "total_requirements": str(total_reqs),
                "rule_based_requirements": str(rule_based_count),
                "baseline_requirements": str(baseline_count),
                "RG_": str(prefix_counts["RG_"]),
                "RW_": str(prefix_counts["RW_"]),
                "RR_": str(prefix_counts["RR_"]),
                "RC_": str(prefix_counts["RC_"]),
                "RA_": str(prefix_counts["RA_"]),
                "RE_": str(prefix_counts["RE_"]),
            }
        )

        print(f"[OK] {ds}: total={total_reqs} | rules={rule_based_count} | baseline={baseline_count}")
        print(f"[OK] Rule outputs: {out_dir / 'rule_based_requirements.txt'}")

    # Write one consolidated summary
    summary_path = outputs_dir / "batch_summary.csv"
    _write_batch_summary(summary_path, summary_rows)
    print(f"\n✅ Batch summary saved to: {summary_path}")


if __name__ == "__main__":
    main()