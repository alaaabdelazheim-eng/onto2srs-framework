from __future__ import annotations

import csv
import json
import hashlib
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, List


DATASETS = ["DS1", "DS2", "DS3", "DS4", "DS5"]
RUNS = 10


def read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_logical_snapshot(outputs_dir: Path, dataset: str) -> Dict[str, Any]:
    ds_dir = outputs_dir / dataset
    metrics_path = ds_dir / "metrics.json"
    trace_path = ds_dir / "traceability.csv"
    srs_path = ds_dir / "generated_srs.txt"

    if not metrics_path.exists():
        raise FileNotFoundError(f"metrics.json not found for {dataset}: {metrics_path}")
    if not trace_path.exists():
        raise FileNotFoundError(f"traceability.csv not found for {dataset}: {trace_path}")
    if not srs_path.exists():
        raise FileNotFoundError(f"generated_srs.txt not found for {dataset}: {srs_path}")

    metrics = read_json(metrics_path)

    # نقارن فقط الحقول المنطقية الثابتة
    snapshot = {
        "dataset": dataset,
        "requirements_count": metrics.get("requirements_count"),
        "baseline_count": metrics.get("baseline_count"),
        "rule_based_count": metrics.get("rule_based_count"),
        "trace_links_count": metrics.get("trace_links_count"),
        "generated_srs_hash": sha256_file(srs_path),
        "traceability_hash": sha256_file(trace_path),
    }
    return snapshot


def run_pipeline(project_root: Path, dataset: str) -> None:
    cmd = [sys.executable, "-m", "src.run_pipeline", dataset]
    result = subprocess.run(
        cmd,
        cwd=str(project_root),
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Run failed for {dataset}\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )


def compare_snapshots(reference: Dict[str, Any], current: Dict[str, Any]) -> List[str]:
    mismatches = []
    for key in reference.keys():
        if reference[key] != current.get(key):
            mismatches.append(
                f"{key}: reference={reference[key]!r}, current={current.get(key)!r}"
            )
    return mismatches


def save_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    project_root = Path(__file__).resolve().parent
    outputs_dir = project_root / "outputs"
    summary_dir = outputs_dir / "_determinism_logical"
    summary_dir.mkdir(parents=True, exist_ok=True)

    all_run_rows: List[Dict[str, Any]] = []
    comparison_rows: List[Dict[str, Any]] = []

    print(f"\nLogical determinism verification started: {RUNS} runs per dataset\n")

    for dataset in DATASETS:
        print(f"Dataset: {dataset}")
        reference_snapshot = None

        for run_idx in range(1, RUNS + 1):
            print(f"  Run {run_idx}/{RUNS} ...")
            run_pipeline(project_root, dataset)
            snapshot = collect_logical_snapshot(outputs_dir, dataset)

            row = {"run": run_idx, **snapshot}
            all_run_rows.append(row)

            if reference_snapshot is None:
                reference_snapshot = snapshot
                comparison_rows.append({
                    "dataset": dataset,
                    "run": run_idx,
                    "match_reference": True,
                    "details": "Reference run"
                })
            else:
                mismatches = compare_snapshots(reference_snapshot, snapshot)
                comparison_rows.append({
                    "dataset": dataset,
                    "run": run_idx,
                    "match_reference": len(mismatches) == 0,
                    "details": " | ".join(mismatches) if mismatches else "Exact logical match"
                })

        print("  Done.\n")

    overall_ok = all(
        r["match_reference"]
        for r in comparison_rows
        if r["details"] != "Reference run"
    )

    save_csv(summary_dir / "determinism_runs.csv", all_run_rows)
    save_csv(summary_dir / "determinism_comparison.csv", comparison_rows)
    save_json(summary_dir / "determinism_runs.json", all_run_rows)
    save_json(summary_dir / "determinism_comparison.json", comparison_rows)
    save_json(summary_dir / "determinism_summary.json", {
        "runs_per_dataset": RUNS,
        "datasets": DATASETS,
        "overall_exact_logical_match": overall_ok
    })

    print("Logical determinism verification completed.\n")
    print(f"Overall exact logical match across repeated runs: {overall_ok}\n")
    print("Saved:")
    print(f"- {summary_dir / 'determinism_runs.csv'}")
    print(f"- {summary_dir / 'determinism_comparison.csv'}")
    print(f"- {summary_dir / 'determinism_runs.json'}")
    print(f"- {summary_dir / 'determinism_comparison.json'}")
    print(f"- {summary_dir / 'determinism_summary.json'}")


if __name__ == "__main__":
    main()