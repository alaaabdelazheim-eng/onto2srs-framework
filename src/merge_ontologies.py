from __future__ import annotations
from pathlib import Path
from typing import List, Tuple
import sys

from owlready2 import get_ontology


def merge_ontologies(
    system_owl: Path,
    domain_owl: Path,
    merged_out: Path,
    mapping: List[Tuple[str, str]] | None = None,
) -> tuple[Path, int]:

    if mapping is None:
        mapping = [
            ("ServiceRequest", "ServiceRequest"),
            ("Customer", "Customer"),
            ("ServiceAgent", "Agent"),
            ("Agent", "Agent"),
            ("SLA", "SLA"),
            ("PriorityLevel", "PriorityLevel"),
        ]

    if not system_owl.exists():
        raise FileNotFoundError(f"System ontology not found: {system_owl}")
    if not domain_owl.exists():
        raise FileNotFoundError(f"Domain ontology not found: {domain_owl}")

    # Windows-safe: load via normal file paths (NOT file:// URIs)
    onto_sys = get_ontology(str(system_owl)).load()
    onto_dom = get_ontology(str(domain_owl)).load()

    # Import domain ontology into system ontology
    if onto_dom not in onto_sys.imported_ontologies:
        onto_sys.imported_ontologies.append(onto_dom)

    added = 0
    with onto_sys:
        for sys_name, dom_name in mapping:
            sys_cls = onto_sys.search_one(iri=f"*#{sys_name}")
            dom_cls = onto_dom.search_one(iri=f"*#{dom_name}")
            if sys_cls and dom_cls:
                if dom_cls not in sys_cls.equivalent_to:
                    sys_cls.equivalent_to.append(dom_cls)
                    added += 1

    merged_out.parent.mkdir(parents=True, exist_ok=True)
    onto_sys.save(file=str(merged_out), format="rdfxml")
    return merged_out, added


def main():
    dataset_id = sys.argv[1].strip() if len(sys.argv) > 1 else "DS1"

    base = Path(__file__).resolve().parents[1]  # onto2srs/
    system_owl = base / "outputs" / dataset_id / "ontology.owl"
    domain_owl = base / "domain" / "domain_ontology.owl"
    merged_out = base / "outputs" / dataset_id / "merged.owl"

    out, added = merge_ontologies(system_owl, domain_owl, merged_out)
    print(f"Bridging axioms added: {added}")
    print(f"Merged ontology saved to: {out}")


if __name__ == "__main__":
    main()