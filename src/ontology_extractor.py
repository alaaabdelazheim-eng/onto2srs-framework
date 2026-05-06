from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple, Optional, Set
import xml.etree.ElementTree as ET


@dataclass
class Extracted:
    classes: List[str]
    data_props: List[Tuple[str, Optional[str]]]                 # (prop, domainClass)
    obj_props: List[Tuple[str, Optional[str], Optional[str]]]   # (prop, domainClass, rangeClass)


def _local_name(iri: str) -> str:
    if not iri:
        return ""
    if "#" in iri:
        return iri.split("#")[-1]
    return iri.rstrip("/").split("/")[-1]


def extract_from_owl(owl_path: Path) -> Extracted:
    """
    Windows-safe extractor that does NOT rely on owlready2 loading.
    Assumes merged.owl is RDF/XML.
    Extracts:
      - owl:Class
      - owl:DatatypeProperty (+ rdfs:domain)
      - owl:ObjectProperty (+ rdfs:domain, rdfs:range)
    """
    owl_path = owl_path.resolve()
    tree = ET.parse(str(owl_path))
    root = tree.getroot()

    NS = {
        "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
        "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
        "owl": "http://www.w3.org/2002/07/owl#",
    }

    classes: Set[str] = set()
    data_props: List[Tuple[str, Optional[str]]] = []
    obj_props: List[Tuple[str, Optional[str], Optional[str]]] = []

    def _read_domain(el) -> Optional[str]:
        d = el.find("rdfs:domain", NS)
        if d is not None:
            iri = d.attrib.get(f"{{{NS['rdf']}}}resource", "")
            name = _local_name(iri)
            return name or None
        return None

    def _read_range(el) -> Optional[str]:
        r = el.find("rdfs:range", NS)
        if r is not None:
            iri = r.attrib.get(f"{{{NS['rdf']}}}resource", "")
            name = _local_name(iri)
            return name or None
        return None

    # 1) owl:Class
    for el in root.findall("owl:Class", NS):
        iri = el.attrib.get(f"{{{NS['rdf']}}}about", "") or el.attrib.get(f"{{{NS['rdf']}}}ID", "")
        name = _local_name(iri)
        if name:
            classes.add(name)

    # 2) owl:DatatypeProperty
    for el in root.findall("owl:DatatypeProperty", NS):
        iri = el.attrib.get(f"{{{NS['rdf']}}}about", "") or el.attrib.get(f"{{{NS['rdf']}}}ID", "")
        p = _local_name(iri)
        if p:
            data_props.append((p, _read_domain(el)))

    # 3) owl:ObjectProperty
    for el in root.findall("owl:ObjectProperty", NS):
        iri = el.attrib.get(f"{{{NS['rdf']}}}about", "") or el.attrib.get(f"{{{NS['rdf']}}}ID", "")
        p = _local_name(iri)
        if p:
            obj_props.append((p, _read_domain(el), _read_range(el)))

    # 4) rdf:Description typed nodes
    for desc in root.findall("rdf:Description", NS):
        about = desc.attrib.get(f"{{{NS['rdf']}}}about", "")
        if not about:
            continue
        name = _local_name(about)

        for t in desc.findall("rdf:type", NS):
            t_iri = t.attrib.get(f"{{{NS['rdf']}}}resource", "")
            t_name = _local_name(t_iri)

            if t_name == "Class" and name:
                classes.add(name)
            elif t_name == "ObjectProperty" and name:
                obj_props.append((name, _read_domain(desc), _read_range(desc)))
            elif t_name == "DatatypeProperty" and name:
                data_props.append((name, _read_domain(desc)))

    classes_list = sorted(classes)
    data_props = sorted(list({(p, d) for (p, d) in data_props}), key=lambda x: x[0])
    obj_props = sorted(list({(p, d, r) for (p, d, r) in obj_props}), key=lambda x: x[0])

    return Extracted(classes=classes_list, data_props=data_props, obj_props=obj_props)

