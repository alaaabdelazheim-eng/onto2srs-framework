# Ontology-Driven Deterministic SRS Generation Framework

## Replication Package

This repository provides the implementation, datasets, and experimental artifacts required to reproduce the results presented in the paper:

**“Deterministic Ontology-Driven Generation of Software Requirements Specifications: A Correctness-by-Construction Framework”**

The framework implements a deterministic ontology-driven transformation pipeline that generates Software Requirements Specifications (SRS) from conceptual models, governance-aware domain ontologies, and declarative governance rules.

---

# Repository Structure

## 1. Datasets (DS1–DS5)

The repository contains five datasets representing controlled semantic escalation scenarios within the Service Request Management domain.

Each dataset includes:
- conceptual model representations (`model.json`)
- generated system ontologies (`ontology.owl`)
- merged ontologies (`merged.owl`)
- generated SRS specifications
- traceability mappings
- evaluation metrics
- execution logs

The datasets progressively introduce governance semantics including:
- SLA and priority management
- workflow and routing policies
- skills and resource allocation
- compliance and audit governance
- escalation mechanisms

---

## 2. Source Code

The `src/` directory contains the Python implementation of the ontology-driven transformation framework, including:
- construction of system ontologies from conceptual models
- generation of governance-aware domain ontologies
- ontology merging and semantic integration
- OWL ontology extraction
- deterministic structural mapping
- rule-based governance-aware requirement generation
- traceability generation
- SRS synthesis

Main modules include:
- `build_ontology.py`
- `build_domain_ontology.py`
- `merge_ontologies.py`
- `ontology_extractor.py`
- `rules.py`
- `run_pipeline.py`

---

## 3. Experimental Outputs

The framework generates:
- Software Requirements Specifications (SRS)
- ontology artifacts (`ontology.owl`, `merged.owl`)
- traceability mappings
- rule-based enrichment outputs
- evaluation metrics
- execution logs

Generated outputs are organized in dataset-specific directories (`DS1`–`DS5`).

---

## 4. Deterministic Reproducibility Experiments

The repository includes reproducibility experiments across DS1–DS5.

For each dataset:
- the transformation pipeline was executed repeatedly
- generated outputs were compared across runs
- requirement counts, rule activations, and traceability structures remained logically identical across all executions

The experiments confirm deterministic reproducibility of the transformation process.

---


## Requirements

- Python 3.10+
- owlready2

Install dependencies using:

```bash
pip install -r requirements.txt
```
## Execution

Run the transformation pipeline using:

```bash
python -m src.run_pipeline DS5
```

Replace `DS5` with any dataset identifier (`DS1`–`DS5`).

---

## Research Focus

The framework investigates deterministic and traceable transformation of structured semantic representations into Software Requirements Specifications (SRS).

The proposed approach emphasizes:
- structural completeness
- traceability by construction
- governance-aware semantic enrichment
- deterministic reproducibility

---

## License

This repository is provided for academic and research purposes only.