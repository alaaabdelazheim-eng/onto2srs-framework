from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Dict, Any, List, Tuple

RULE_PREFIXES = ("RG_", "RC_", "RA_", "RE_", "RW_", "RR_")


def _read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_traceability_csv(path: Path) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append({k: (v or "").strip() for k, v in row.items()})
    return rows


def _compute_counts_from_trace(rows: List[Dict[str, str]]) -> Tuple[int, int, int, int]:
    """
    Returns:
        (requirements_count, baseline_count, rule_based_count, trace_links_count)

    - requirements_count = unique requirement IDs in traceability.csv
    - baseline_count = count of requirements whose rule is not rule-based
    - rule_based_count = count of requirements whose rule starts with RULE_PREFIXES
    - trace_links_count = total rows in traceability.csv
    """
    trace_links_count = len(rows)

    by_req: Dict[str, str] = {}
    for r in rows:
        req_id = r.get("requirement_id", "")
        rule = r.get("rule", "")
        if req_id:
            by_req.setdefault(req_id, rule)

    requirements_count = len(by_req)
    baseline_count = 0
    rule_based_count = 0

    for rule in by_req.values():
        if rule.startswith(RULE_PREFIXES):
            rule_based_count += 1
        else:
            baseline_count += 1

    return requirements_count, baseline_count, rule_based_count, trace_links_count


def _safe_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _safe_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _safe_write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def collect_results(project_root: Path) -> List[Dict[str, Any]]:
    outputs_dir = project_root / "outputs"
    if not outputs_dir.exists():
        raise FileNotFoundError(f"outputs folder not found: {outputs_dir}")

    summary: List[Dict[str, Any]] = []

    for ds_out in sorted(p for p in outputs_dir.iterdir() if p.is_dir()):
        # تجاهل مجلد الملخص نفسه إن وجد
        if ds_out.name == "_summary":
            continue

        metrics_path = ds_out / "metrics.json"
        trace_path = ds_out / "traceability.csv"
        srs_path = ds_out / "generated_srs.txt"
        system_owl_path = ds_out / "ontology.owl"
        merged_owl_path = ds_out / "merged.owl"
        run_log_path = ds_out / "run.log"

        # تجاهل أي مجلد لا يحتوي نتائج تشغيل حقيقية
        if not any(p.exists() for p in [metrics_path, trace_path, srs_path, system_owl_path, merged_owl_path, run_log_path]):
            continue

        metrics: Dict[str, Any] = {}
        metrics_error = ""
        if metrics_path.exists():
            try:
                metrics = _read_json(metrics_path)
            except Exception as e:
                metrics_error = str(e)

        requirements_count = metrics.get("requirements_count")
        baseline_count = metrics.get("baseline_count")
        rule_based_count = metrics.get("rule_based_count")
        trace_links_count = metrics.get("trace_links_count")

        computed_requirements_count = ""
        computed_baseline_count = ""
        computed_rule_based_count = ""
        computed_trace_links_count = ""
        trace_error = ""

        if trace_path.exists():
            try:
                rows = _read_traceability_csv(trace_path)
                req_c, base_c, rule_c, trace_c = _compute_counts_from_trace(rows)

                computed_requirements_count = req_c
                computed_baseline_count = base_c
                computed_rule_based_count = rule_c
                computed_trace_links_count = trace_c

                if requirements_count is None:
                    requirements_count = req_c
                if baseline_count is None:
                    baseline_count = base_c
                if rule_based_count is None:
                    rule_based_count = rule_c
                if trace_links_count is None:
                    trace_links_count = trace_c

            except Exception as e:
                trace_error = str(e)

        dataset_id = metrics.get("dataset_id") or ds_out.name
        domain = metrics.get("domain", "")
        timestamp = metrics.get("timestamp", "")

        # تحقق من الاتساق بين metrics والـ computed values
        metrics_match_trace = ""
        if trace_path.exists() and metrics_path.exists() and not trace_error and not metrics_error:
            metrics_match_trace = (
                requirements_count == computed_requirements_count
                and baseline_count == computed_baseline_count
                and rule_based_count == computed_rule_based_count
                and trace_links_count == computed_trace_links_count
            )

        row_out: Dict[str, Any] = {
            "dataset_id": dataset_id,
            "domain": domain,
            "timestamp": timestamp,
            "requirements_count": requirements_count if requirements_count is not None else "",
            "baseline_count": baseline_count if baseline_count is not None else "",
            "rule_based_count": rule_based_count if rule_based_count is not None else "",
            "trace_links_count": trace_links_count if trace_links_count is not None else "",
            "computed_requirements_count": computed_requirements_count,
            "computed_baseline_count": computed_baseline_count,
            "computed_rule_based_count": computed_rule_based_count,
            "computed_trace_links_count": computed_trace_links_count,
            "metrics_match_trace": metrics_match_trace,
            "metrics_file_exists": metrics_path.exists(),
            "traceability_file_exists": trace_path.exists(),
            "srs_file_exists": srs_path.exists(),
            "system_ontology_exists": system_owl_path.exists(),
            "merged_ontology_exists": merged_owl_path.exists(),
            "run_log_exists": run_log_path.exists(),
            "metrics_read_error": metrics_error,
            "trace_read_error": trace_error,
            "outputs_folder": str(ds_out),
            "metrics_file": str(metrics_path) if metrics_path.exists() else "",
            "traceability_file": str(trace_path) if trace_path.exists() else "",
            "generated_srs_file": str(srs_path) if srs_path.exists() else "",
            "system_ontology_file": metrics.get("system_ontology_file", str(system_owl_path) if system_owl_path.exists() else ""),
            "merged_ontology_file": metrics.get("merged_ontology_file", str(merged_owl_path) if merged_owl_path.exists() else ""),
            "dataset_folder": metrics.get("dataset_folder", ""),
        }

        summary.append(row_out)

    return summary


def print_table(rows: List[Dict[str, Any]]) -> None:
    if not rows:
        print("No datasets found under outputs/.")
        return

    cols = [
        "dataset_id",
        "requirements_count",
        "baseline_count",
        "rule_based_count",
        "trace_links_count",
        "metrics_match_trace",
    ]

    widths = {c: max(len(c), max(len(str(r.get(c, ""))) for r in rows)) for c in cols}

    sep = " | "
    header = sep.join(c.ljust(widths[c]) for c in cols)
    line = "-+-".join("-" * widths[c] for c in cols)

    print(header)
    print(line)

    for r in rows:
        print(sep.join(str(r.get(c, "")).ljust(widths[c]) for c in cols))


def print_comparison_with_expected(rows: List[Dict[str, Any]]) -> None:
    expected = {
        "DS1": {"requirements_count": 18, "baseline_count": 18, "rule_based_count": 0, "trace_links_count": 18},
        "DS2": {"requirements_count": 30, "baseline_count": 27, "rule_based_count": 3, "trace_links_count": 30},
        "DS3": {"requirements_count": 35, "baseline_count": 33, "rule_based_count": 2, "trace_links_count": 35},
        "DS4": {"requirements_count": 33, "baseline_count": 31, "rule_based_count": 2, "trace_links_count": 33},
        "DS5": {"requirements_count": 54, "baseline_count": 47, "rule_based_count": 7, "trace_links_count": 54},
    }

    print("\nComparison with expected results:\n")
    print("Dataset | Match | Details")
    print("-" * 90)

    for r in rows:
        ds = str(r.get("dataset_id", ""))
        if ds not in expected:
            print(f"{ds:7} | N/A   | No expected reference defined")
            continue

        exp = expected[ds]
        actual = {
            "requirements_count": r.get("requirements_count"),
            "baseline_count": r.get("baseline_count"),
            "rule_based_count": r.get("rule_based_count"),
            "trace_links_count": r.get("trace_links_count"),
        }

        mismatches = []
        for k, v in exp.items():
            if actual.get(k) != v:
                mismatches.append(f"{k}: expected {v}, got {actual.get(k)}")

        if mismatches:
            print(f"{ds:7} | No    | " + "; ".join(mismatches))
        else:
            print(f"{ds:7} | Yes   | All counts match expected values")


def main() -> None:
    project_root = Path(__file__).resolve().parent
    rows = collect_results(project_root)

    rows_sorted = sorted(rows, key=lambda x: str(x.get("dataset_id", "")))

    out_dir = project_root / "outputs" / "_summary"
    out_dir.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "dataset_id",
        "domain",
        "timestamp",
        "requirements_count",
        "baseline_count",
        "rule_based_count",
        "trace_links_count",
        "computed_requirements_count",
        "computed_baseline_count",
        "computed_rule_based_count",
        "computed_trace_links_count",
        "metrics_match_trace",
        "metrics_file_exists",
        "traceability_file_exists",
        "srs_file_exists",
        "system_ontology_exists",
        "merged_ontology_exists",
        "run_log_exists",
        "metrics_read_error",
        "trace_read_error",
        "system_ontology_file",
        "merged_ontology_file",
        "dataset_folder",
        "outputs_folder",
        "metrics_file",
        "traceability_file",
        "generated_srs_file",
    ]

    _safe_write_csv(out_dir / "results_summary.csv", rows_sorted, fieldnames)
    _safe_write_json(out_dir / "results_summary.json", rows_sorted)

    print("\nSummary (generated from outputs/*):\n")
    print_table(rows_sorted)
    print_comparison_with_expected(rows_sorted)

    print(f"\nSaved:")
    print(f"- {out_dir / 'results_summary.csv'}")
    print(f"- {out_dir / 'results_summary.json'}")


if __name__ == "__main__":
    main()