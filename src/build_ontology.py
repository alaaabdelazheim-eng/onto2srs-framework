from __future__ import annotations
from pathlib import Path
from typing import Dict, Any, Tuple, Optional
import re

from owlready2 import (
    get_ontology,
    Thing,
    DataProperty,
    ObjectProperty,
    FunctionalProperty,
)

def _safe_name(name: str) -> str:
    name = re.sub(r"[^A-Za-z0-9_]", "_", name.strip())
    if not name:
        return "Unnamed"
    if name[0].isdigit():
        name = f"X_{name}"
    return name

def _parse_cardinality(s: str) -> Tuple[Optional[int], Optional[int]]:
    s = (s or "").strip()
    if not s:
        return None, None
    if s == "*":
        return 0, None
    if ".." in s:
        a, b = s.split("..", 1)
        a = a.strip()
        b = b.strip()
        min_v = int(a) if a.isdigit() else 0
        max_v = None if b == "*" else int(b)
        return min_v, max_v
    if s.isdigit():
        v = int(s)
        return v, v
    return None, None

def build_ontology_from_model(model: Dict[str, Any], ontology_path: Path) -> Path:
    ontology_path.parent.mkdir(parents=True, exist_ok=True)

    dataset_id = _safe_name(model.get("dataset_id", "DS1"))
    onto_iri = f"http://example.org/onto2srs/{dataset_id}#"
    onto = get_ontology(onto_iri)

    with onto:
        # --------- Classes ----------
        class_map: Dict[str, Thing] = {}
        for ent in model.get("entities", []):
            raw = ent["name"]
            name = _safe_name(raw)
            cls = type(name, (Thing,), {})
            class_map[raw] = cls  # map raw name -> class

        # --------- Data Properties ----------
        # Each attribute becomes a DataProperty with domain and range (basic XSD typing as comments)
        for ent in model.get("entities", []):
            ent_raw = ent["name"]
            ent_cls = class_map[ent_raw]

            for att in ent.get("attributes", []):
                att_raw = att["name"]
                att_name = _safe_name(att_raw)

                prop = onto.search_one(iri=f"*#{att_name}")
                if prop is None:
                    prop = type(att_name, (DataProperty,), {})

                # domain (append to keep multi-domain safe)
                if ent_cls not in prop.domain:
                    prop.domain.append(ent_cls)

                # store declared datatype as comment (يمكن لاحقًا تحويلها لـ range xsd:* إذا رغبتِ)
                dtype = (att.get("type") or "string")
                prop.comment.append(f"declared_type:{dtype}")

        # --------- Object Properties ----------
        for rel in model.get("relations", []):
            rel_raw = rel["name"]
            rel_name = _safe_name(rel_raw)

            from_raw = rel["from"]
            to_raw = rel["to"]
            from_cls = class_map[from_raw]
            to_cls = class_map[to_raw]

            prop = onto.search_one(iri=f"*#{rel_name}")
            if prop is None:
                prop = type(rel_name, (ObjectProperty,), {})

            prop.domain = [from_cls]
            prop.range = [to_cls]

            cf = rel.get("cardinality_from", "")
            ct = rel.get("cardinality_to", "")

            # Keep readable annotations (OK for traceability)
            prop.comment.append(f"cardinality_from:{cf}")
            prop.comment.append(f"cardinality_to:{ct}")

            # Apply OWL semantics: from-side multiplicity -> restrictions on FROM class
            min_from, max_from = _parse_cardinality(cf)

            if max_from == 1:
                # each subject has at most one object
                if FunctionalProperty not in prop.is_a:
                    prop.is_a.append(FunctionalProperty)

            # Add min/max restrictions onto FROM class (stronger semantics)
            if min_from is not None and min_from > 0:
                from_cls.is_a.append(prop.min(min_from, to_cls))
            if max_from is not None:
                from_cls.is_a.append(prop.max(max_from, to_cls))

    onto.save(file=str(ontology_path), format="rdfxml")
    return ontology_path