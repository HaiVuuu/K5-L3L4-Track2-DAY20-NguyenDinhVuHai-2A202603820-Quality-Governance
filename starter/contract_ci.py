from typing import Literal

from lib.contracts import (contract_columns, contract_primary_key, enum, fixture_valid, logical_type,
                           migration_matches, valid_contract, version)
from lib.types import Approval, Change, CiResult, Contract, Migration, Ownership

_MINOR_KINDS = {"ADD", "TYPE", "REQUIRED", "ENUM", "CLASSIFICATION"}


def classify_changes(base: Contract, proposed: Contract) -> list[Change]:
    old, new = contract_columns(base), contract_columns(proposed)
    changes: list[Change] = []
    for field in sorted(old.keys() - new.keys()):
        changes.append(Change(field, "REMOVE", "BREAKING", old[field]))
    for field in sorted(new.keys() - old.keys()):
        classification = "BREAKING" if new[field].get("required") else "COMPATIBLE"
        changes.append(Change(field, "ADD", classification, after=new[field]))

    for field in sorted(old.keys() & new.keys()):
        old_type, new_type = logical_type(old[field]), logical_type(new[field])
        if old_type != new_type:
            classification = "COMPATIBLE" if (old_type, new_type) == ("int", "bigint") else "BREAKING"
            changes.append(Change(field, "TYPE", classification, old_type, new_type))

        old_req, new_req = bool(old[field].get("required")), bool(new[field].get("required"))
        if old_req != new_req:
            classification = "BREAKING" if new_req else "COMPATIBLE"
            changes.append(Change(field, "REQUIRED", classification, old_req, new_req))

        old_enum, new_enum = enum(old[field]), enum(new[field])
        if old_enum != new_enum:
            widened = old_enum is not None and (new_enum is None or set(old_enum) <= set(new_enum))
            classification = "COMPATIBLE" if widened else "BREAKING"
            changes.append(Change(field, "ENUM", classification, old_enum, new_enum))

        old_desc, new_desc = old[field].get("description"), new[field].get("description")
        if old_desc != new_desc:
            changes.append(Change(field, "DESCRIPTION", "COMPATIBLE", old_desc, new_desc))

        old_cls, new_cls = old[field].get("classification"), new[field].get("classification")
        if old_cls != new_cls:
            changes.append(Change(field, "CLASSIFICATION", "COMPATIBLE", old_cls, new_cls))

    old_pk, new_pk = contract_primary_key(base), contract_primary_key(proposed)
    if old_pk != new_pk:
        changes.append(Change("primary_key", "PRIMARY_KEY", "BREAKING", old_pk, new_pk))

    return changes


def required_bump(changes: list[Change]) -> Literal["major", "minor", "patch"]:
    if any(c.classification == "BREAKING" for c in changes):
        return "major"
    if any(c.kind in _MINOR_KINDS for c in changes):
        return "minor"
    return "patch"


def contract_gate(base: Contract, proposed: Contract, migration: Migration | None,
                  trusted_approvals: list[Approval], ownership: Ownership,
                  rows: list[dict[str, object]]) -> CiResult:
    if (not valid_contract(base) or not valid_contract(proposed)
            or base.document["id"] != proposed.document["id"]):
        return CiResult("BLOCK", "INVALID_CONTRACT")

    changes = classify_changes(base, proposed)
    old_v, new_v = version(base), version(proposed)
    bump = required_bump(changes)

    if bump == "major" and new_v[0] <= old_v[0]:
        return CiResult("BLOCK", "BREAKING_REQUIRES_MAJOR", "SKIPPED", changes)

    if new_v <= old_v or (bump == "minor" and new_v[0] == old_v[0] and new_v[1] <= old_v[1]):
        return CiResult("BLOCK", "VERSION_BUMP_TOO_SMALL", "SKIPPED", changes)

    major_bumped = new_v[0] > old_v[0]
    if major_bumped:
        approved_consumers = {
            a.consumer_id
            for a in trusted_approvals
            if a.to_version == proposed.document["version"]
            and a.candidate_sha256 == proposed.sha256
        }
        if not (set(ownership.required_consumers) <= approved_consumers):
            return CiResult("BLOCK", "MISSING_CONSUMER_APPROVAL", "SKIPPED", changes)
        if not migration_matches(base, proposed, migration):
            return CiResult("BLOCK", "MIGRATION_MISMATCH", "SKIPPED", changes)

    if not fixture_valid(proposed, rows, migration if major_bumped else None):
        return CiResult("BLOCK", "FIXTURE_FAILED", "FAIL", changes)

    reason = "MIGRATION_VERIFIED" if major_bumped else "COMPATIBLE_CHANGE"
    return CiResult("PASS", reason, "PASS", changes)