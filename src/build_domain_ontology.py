from pathlib import Path
from owlready2 import get_ontology, Thing, ObjectProperty, DataProperty, FunctionalProperty


def build_domain_ontology(output_path: Path) -> None:
    onto = get_ontology("http://example.org/domain_ontology.owl")

    with onto:
        # ---------- Core Concepts ----------
        class ServiceRequest(Thing):
            pass

        class SLA(Thing):
            pass

        class PriorityLevel(Thing):
            pass

        # ---------- Object Properties ----------
        class governedBySLA(ObjectProperty):
            domain = [ServiceRequest]
            range = [SLA]

        class hasPriority(ObjectProperty):
            domain = [ServiceRequest]
            range = [PriorityLevel]

        # ---------- Data Properties ----------
        class priorityRank(DataProperty, FunctionalProperty):
            domain = [PriorityLevel]
            range = [int]

        class priorityLabel(DataProperty, FunctionalProperty):
            domain = [PriorityLevel]
            range = [str]

        # ---------- Cardinality Restrictions (Core Governance) ----------
        # Every request has exactly one priority
        ServiceRequest.is_a.append(hasPriority.exactly(1, PriorityLevel))

        # SLA is optional in baseline; DS2+ will enforce exactly 1 via profile/rules
        ServiceRequest.is_a.append(governedBySLA.max(1, SLA))

        # ---------- Priority Individuals (P1..P5) ----------
        p1 = PriorityLevel("P1_Critical")
        p1.priorityRank = 1
        p1.priorityLabel = "Critical"

        p2 = PriorityLevel("P2_High")
        p2.priorityRank = 2
        p2.priorityLabel = "High"

        p3 = PriorityLevel("P3_Medium")
        p3.priorityRank = 3
        p3.priorityLabel = "Medium"

        p4 = PriorityLevel("P4_Low")
        p4.priorityRank = 4
        p4.priorityLabel = "Low"

        p5 = PriorityLevel("P5_VeryLow")
        p5.priorityRank = 5
        p5.priorityLabel = "Very Low"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    onto.save(file=str(output_path), format="rdfxml")
    print(f"Updated domain ontology saved to: {output_path}")


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[1]
    out = base / "domain" / "domain_ontology.owl"
    build_domain_ontology(out)