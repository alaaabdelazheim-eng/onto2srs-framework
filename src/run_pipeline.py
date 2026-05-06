from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List, Tuple
from datetime import datetime, UTC

from .build_ontology import build_ontology_from_model
from .merge_ontologies import merge_ontologies
from .ontology_extractor import extract_from_owl
from .rules import apply_rule_layer, RULE_PREFIXES, build_global_aliases


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _safe_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _safe_write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _rid_factory():
    i = 0
    def rid(prefix: str) -> str:
        nonlocal i
        i += 1
        return f"{prefix}-{i:03d}"
    return rid


def generate_requirements_from_owl(owl_path: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Baseline generation (R1/R2/R3) + rule-layer augmentation (RG/RC/RA/RE/..).
    Returns (reqs, traces, stats).
    """
    rid = _rid_factory()
    extracted = extract_from_owl(owl_path)

    reqs: List[Dict[str, Any]] = []
    traces: List[Dict[str, Any]] = []

    # ---- R1: class -> data requirement
    for cls in extracted.classes:
        r = rid("FR")
        reqs.append({"id": r, "type": "Functional", "text": f"The system shall store and manage {cls} information."})
        traces.append({"requirement_id": r, "source": f"OWL:Class:{cls}", "rule": "R1_CLASS_TO_DATA_REQ"})

    # ---- R2: datatype property -> attribute requirement
    for (p, dom) in extracted.data_props:
        dom = dom or "Entity"
        r = rid("FR")
        reqs.append({"id": r, "type": "Functional", "text": f"The system shall record {p} as an attribute of {dom}."})
        traces.append({"requirement_id": r, "source": f"OWL:DataProperty:{p}", "rule": "R2_DATAPROP_TO_ATTR_REQ"})

    # ---- R3: object property -> relationship requirement
    for (p, dom, ran) in extracted.obj_props:
        dom = dom or "Entity"
        ran = ran or "Entity"
        r = rid("FR")
        reqs.append({"id": r, "type": "Functional", "text": f"The system shall maintain the relationship {p} between {dom} and {ran}."})
        traces.append({"requirement_id": r, "source": f"OWL:ObjectProperty:{p}", "rule": "R3_OBJPROP_TO_REL_REQ"})

    # ---- Rule Layer (adds RG_/RC_/RA_/RE_)
    aliases = build_global_aliases()
    # convert extracted types into what rules expect
    obj_props = [(p, dom or "Entity", ran or "Entity") for (p, dom, ran) in extracted.obj_props]
    data_props = [(p, dom or "Entity") for (p, dom) in extracted.data_props]

    added = apply_rule_layer(
        obj_props=obj_props,
        data_props=data_props,
        rid=rid,
        reqs=reqs,
        traces=traces,
        aliases=aliases
    )

    stats = {
        "rule_based_count": added,
        "baseline_count": len(reqs) - added,
        "total": len(reqs),
    }
    return reqs, traces, stats


def _format_srs(reqs: List[Dict[str, Any]], traces: List[Dict[str, Any]]) -> str:
    # map requirement_id -> rule code
    rule_by_req_id = {t["requirement_id"]: t["rule"] for t in traces}

    rule_based_lines = []
    baseline_lines = []

    for r in reqs:
        rule_code = rule_by_req_id.get(r["id"], "")
        line = f"{r['id']} [{r['type']}]: {r['text']}"
        if rule_code.startswith(RULE_PREFIXES):
            rule_based_lines.append(f"{line}  (Rule: {rule_code})")
        else:
            baseline_lines.append(line)

    # stable ordering
    rule_based_lines.sort()
    baseline_lines.sort()

    srs_lines = []
    srs_lines.append("1. Functional Requirements (Rule-Based)")
    srs_lines.append("")
    if rule_based_lines:
        srs_lines.extend(rule_based_lines)
    else:
        srs_lines.append("No rule-based functional requirements were generated for this dataset.")
    srs_lines.append("")
    srs_lines.append("2. Data Dictionary Requirements (Baseline)")
    srs_lines.append("")
    if baseline_lines:
        srs_lines.extend(baseline_lines)
    else:
        srs_lines.append("No baseline requirements were generated.")
    srs_lines.append("")
    return "\n".join(srs_lines)


def run(dataset_folder_name: str) -> None:
    """
    dataset_folder_name examples:
      DS1_service, DS2_sla, DS3_workflow, DS4_resources, DS5_composite
    """
    base = Path(__file__).resolve().parents[1]
    dataset_dir = base / "datasets" / dataset_folder_name
    if not dataset_dir.exists():
        raise FileNotFoundError(f"Dataset folder not found: {dataset_dir}")

    model_path = dataset_dir / "model.json"
    if not model_path.exists():
        raise FileNotFoundError(f"model.json not found: {model_path}")

    model = json.loads(model_path.read_text(encoding="utf-8"))

    out_dir = base / "outputs" / dataset_folder_name
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1) Build system ontology from model (OntoUML/JSON -> OWL)
    system_owl = out_dir / "ontology.owl"
    build_ontology_from_model(model, system_owl)

    # 2) Merge with external domain ontology
    domain_owl = base / "domain" / "domain_ontology.owl"
    if not domain_owl.exists():
        raise FileNotFoundError(f"Domain ontology not found: {domain_owl}")

    merged_owl = out_dir / "merged.owl"
    merge_ontologies(system_owl, domain_owl, merged_owl)

    # 3) Generate requirements from merged OWL
    reqs, traces, stats = generate_requirements_from_owl(merged_owl)

    # 4) Save outputs
    srs_text = _format_srs(reqs, traces)
    _safe_write_text(out_dir / "generated_srs.txt", srs_text)

    trace_csv = "requirement_id,source,rule\n" + "\n".join(
        [f"{t['requirement_id']},{t['source']},{t['rule']}" for t in traces]
    )
    _safe_write_text(out_dir / "traceability.csv", trace_csv)

    metrics = {
        "dataset_id": model.get("dataset_id"),
        "domain": model.get("domain"),
        "timestamp": _now_iso(),
        "requirements_count": len(reqs),
        "trace_links_count": len(traces),
        "rule_based_count": stats["rule_based_count"],
        "baseline_count": stats["baseline_count"],
        "system_ontology_file": str(system_owl),
        "merged_ontology_file": str(merged_owl),
        "dataset_folder": str(dataset_dir),
    }
    _safe_write_json(out_dir / "metrics.json", metrics)

    _safe_write_text(out_dir / "run.log", f"OK | dataset={dataset_folder_name} | reqs={len(reqs)} | merged={merged_owl}\n")

    print(f"Done. Outputs in: {out_dir}")
    print(f"System ontology: {system_owl}")
    print(f"Merged ontology: {merged_owl}")


def main(argv: List[str]) -> None:
    if not argv:
        raise SystemExit("Usage: python -m src.run_pipeline <DATASET_FOLDER_NAME>  (e.g., DS1_service)")
    run(argv[0])


if __name__ == "__main__":
    import sys
    main(sys.argv[1:])


