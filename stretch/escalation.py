from datetime import timedelta

from lib.clock import parse_utc, utc

_EVIDENCE = [
    "results/gate.json",
    "results/ci/summary.json",
    "results/lineage/full/events.jsonl",
]


def validate_raci(change_raci: dict) -> dict:
    a_roles = [role for role, code in change_raci.items() if code == "A"]
    r_roles = [role for role, code in change_raci.items() if code == "R"]
    return {
        "valid": len(a_roles) == 1 and len(r_roles) >= 1,
        "accountable": a_roles[0] if len(a_roles) == 1 else None,
    }


def escalation_decision(incident: dict, charter: dict) -> dict:
    severity = incident["severity"]
    row = next((r for r in charter["escalation"] if r["severity"] == severity), None)
    if row is None:
        raise ValueError(f"Unknown severity: {severity}")

    respond_by = utc(parse_utc(incident["detected_at"]) + timedelta(minutes=row["respond_minutes"]))
    affected = set(incident.get("columns", ()))
    notify = sorted(
        c["id"]
        for c in charter.get("consumers", ())
        if affected & set(c.get("columns") or c.get("reads") or ())
    )
    consulted = sorted(role for role, code in charter.get("change_raci", {}).items() if code == "C")

    return {
        "incident_id": incident["id"],
        "decider": row["decider"],
        "exception_approver": row["exception_approver"],
        "respond_by": respond_by,
        "notify": notify,
        "consulted": consulted,
        "evidence": list(_EVIDENCE),
    }