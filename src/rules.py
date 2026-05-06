from __future__ import annotations
from typing import Dict, List, Tuple, Callable, Any


RULE_PREFIXES = ("RG_", "RC_", "RA_", "RE_", "RW_", "RR_")


def _canon(name: str, aliases: Dict[str, str]) -> str:
    """Map any synonym -> canonical term."""
    if not name:
        return ""
    return aliases.get(name, name)


def build_global_aliases() -> Dict[str, str]:
    """
    Global alias dictionary across all datasets.
    You can expand this over time without breaking experiments.
    """
    return {
        # Core governance
        "SLA": "SLA",
        "ServiceLevelAgreement": "SLA",
        "governedBySLA": "governedBySLA",
        "appliesSLA": "governedBySLA",
        "hasSLA": "governedBySLA",

        "PriorityLevel": "PriorityLevel",
        "Priority": "PriorityLevel",
        "hasPriority": "hasPriority",
        "priority": "hasPriority",

        # Time/deadline (for SLA breach risk)
        "deadlineAt": "deadlineAt",
        "dueAt": "deadlineAt",
        "resolutionTimeHours": "resolutionTimeHours",
        "resolutionHours": "resolutionTimeHours",

        # Audit
        "AuditTrail": "AuditTrail",
        "AuditEvent": "AuditEvent",
        "hasAuditTrail": "hasAuditTrail",
        "recordsEvent": "recordsEvent",

        # Compliance
        "ComplianceRule": "ComplianceRule",
        "mustComplyWith": "mustComplyWith",

        # Escalation
        "EscalationEvent": "EscalationEvent",
        "EscalationPolicy": "EscalationPolicy",
        "triggersEscalation": "triggersEscalation",
        "triggeredBy": "triggeredBy",
        "appliesPolicy": "appliesPolicy",
    }


def apply_rule_layer(
    obj_props: List[Tuple[str, str, str]],
    data_props: List[Tuple[str, str]],
    rid: Callable[[str], str],
    reqs: List[Dict[str, Any]],
    traces: List[Dict[str, Any]],
    aliases: Dict[str, str] | None = None,
) -> int:
    """
    Add domain-governance requirements on top of baseline ontology-to-requirement mapping.
    Returns number of rule-based requirements added.
    """
    if aliases is None:
        aliases = build_global_aliases()

    # Canonicalize
    obj = [(_canon(p, aliases), _canon(d, aliases), _canon(r, aliases)) for (p, d, r) in obj_props]
    dps = [(_canon(p, aliases), _canon(d, aliases)) for (p, d) in data_props]

    obj_set = {(p, d, r) for (p, d, r) in obj}
    dp_set = {(p, d) for (p, d) in dps}

    added = 0

    def _add(text: str, source_prop: str, rule_code: str):
        nonlocal added
        r_id = rid("FR")
        reqs.append({"id": r_id, "type": "Functional", "text": text})
        traces.append({"requirement_id": r_id, "source": f"OWL:ObjectProperty:{source_prop}", "rule": rule_code})
        added += 1

    # --- RG: SLA association & governance ---
    if ("governedBySLA", "ServiceRequest", "SLA") in obj_set:
        _add(
            "The system shall associate each ServiceRequest with an SLA and enforce SLA-governed handling of the request.",
            "governedBySLA",
            "RG_SLA_ASSOCIATION",
        )

        # SLA breach risk requires deadlineAt + resolutionTimeHours to exist somewhere
        has_deadline = ("deadlineAt", "ServiceRequest") in dp_set
        has_resolution = ("resolutionTimeHours", "SLA") in dp_set
        if has_deadline and has_resolution:
            _add(
                "The system shall compute and expose the SLA breach risk for each ServiceRequest based on its deadline and the governing SLA resolution time.",
                "governedBySLA",
                "RG_SLA_BREACH_RISK",
            )

    # --- RG: Priority assignment semantics ---
    if ("hasPriority", "ServiceRequest", "PriorityLevel") in obj_set:
        _add(
            "The system shall assign exactly one PriorityLevel to each ServiceRequest and use it to guide request processing order.",
            "hasPriority",
            "RG_PRIORITY_ASSIGNMENT",
        )

    # --- RC: Compliance link ---
    if ("mustComplyWith", "ServiceRequest", "ComplianceRule") in obj_set:
        _add(
            "The system shall ensure each ServiceRequest is validated against its associated ComplianceRule(s) before closure or fulfillment.",
            "mustComplyWith",
            "RC_COMPLIANCE_LINKING",
        )

    # --- RA: Audit trail per request ---
    if ("hasAuditTrail", "ServiceRequest", "AuditTrail") in obj_set:
        _add(
            "The system shall maintain an AuditTrail for each ServiceRequest, capturing key lifecycle actions and state changes.",
            "hasAuditTrail",
            "RA_AUDIT_TRAIL_PER_REQUEST",
        )

    if ("recordsEvent", "AuditTrail", "AuditEvent") in obj_set:
        _add(
            "The system shall record each AuditEvent into an AuditTrail, including event type and timestamp for traceability and accountability.",
            "recordsEvent",
            "RA_AUDIT_EVENT_RECORDING",
        )

    # --- RE: Escalation trigger ---
    if ("triggersEscalation", "ServiceRequest", "EscalationEvent") in obj_set:
        _add(
            "The system shall trigger an EscalationEvent when escalation conditions are met (e.g., SLA breach risk or overdue requests).",
            "triggersEscalation",
            "RE_ESCALATION_TRIGGER",
        )

    return added

