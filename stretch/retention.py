from datetime import datetime, timedelta

from lib.clock import parse_utc, utc

BREACH_MIN_YEARS = 5
UNIT_DAYS = {"d": 1, "day": 1, "days": 1, "y": 365, "year": 365, "years": 365}
DSAR_RULES = {
    "withdraw": (15, 15), "restrict": (15, 15), "object": (15, 15),
    "access": (10, 10), "rectify": (10, 10),
    "delete": (20, 20),
    "protect": (15, 15),
}


def _add_years(dt: datetime, years: int) -> datetime:
    try:
        return dt.replace(year=dt.year + years)
    except ValueError:
        # 29/02 ở năm nhuận lùi về 28/02 ở năm đích không nhuận
        return dt.replace(year=dt.year + years, day=28)


def contract_retention_days(contract: dict) -> dict:
    result = {}
    for item in contract.get("slaProperties") or []:
        if item.get("property") != "retention":
            continue
        unit = str(item.get("unit", "")).lower()
        if unit not in UNIT_DAYS:
            raise ValueError(f"Unsupported retention unit: {item.get('unit')}")
        key = item.get("element") or "*"
        result[key] = int(item["value"]) * UNIT_DAYS[unit]
    return result


def retention_plan(assets: list, now: str) -> list:
    now_dt = parse_utc(now)
    plan = []

    for asset in sorted(assets, key=lambda a: a["id"]):
        kind = asset["kind"]
        retention_days = asset.get("retention_days")

        if kind == "aggregate":
            if retention_days is None:
                plan.append({"id": asset["id"], "action": "keep", "expires_at": None})
                continue
            exp_dt = parse_utc(asset["created_at"]) + timedelta(days=retention_days)
        elif kind == "personal":
            if retention_days is None:
                plan.append({"id": asset["id"], "action": "policy_violation", "expires_at": None})
                continue
            exp_dt = parse_utc(asset["created_at"]) + timedelta(days=retention_days)
        elif kind == "breach_record":
            remediated_at = asset.get("remediated_at")
            if retention_days is None or not remediated_at:
                plan.append({"id": asset["id"], "action": "policy_violation", "expires_at": None})
                continue
            base_dt = parse_utc(remediated_at)
            exp_dt = base_dt + timedelta(days=retention_days)
            if exp_dt < _add_years(base_dt, BREACH_MIN_YEARS):
                plan.append({"id": asset["id"], "action": "policy_violation", "expires_at": None})
                continue
        else:
            raise ValueError(f"Unknown asset kind: {kind}")

        if now_dt < exp_dt:
            action = "keep"
        elif asset.get("legal_hold"):
            action = "retain_legal_hold"
        else:
            action = "purge"
        plan.append({"id": asset["id"], "action": action, "expires_at": utc(exp_dt)})

    return plan


def dsar_deadlines(request_type: str, received_at: str, holidays: list | None = None,
                   extended: bool = False) -> dict:
    if request_type not in DSAR_RULES:
        raise ValueError(f"Unknown DSAR request_type: {request_type}")
    rx = parse_utc(received_at)
    holiday_set = set(holidays or ())

    respond_dt = rx
    business_days = 0
    while business_days < 2:
        respond_dt += timedelta(days=1)
        if respond_dt.weekday() < 5 and respond_dt.date().isoformat() not in holiday_set:
            business_days += 1

    days, ext = DSAR_RULES[request_type]
    complete_dt = rx + timedelta(days=days + (ext if extended else 0))
    return {"respond_by": utc(respond_dt), "complete_by": utc(complete_dt)}