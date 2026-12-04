import statistics


def _unit(prop: dict):
    for item in prop.get("customProperties") or []:
        if item.get("property") == "unit":
            return item.get("value")
    return None


def classify_unit_change(base_props: list, candidate_props: list) -> list:
    base = {p["name"]: p for p in base_props}
    cand = {p["name"]: p for p in candidate_props}
    changes = []
    for col in sorted(base.keys() & cand.keys()):
        u_base, u_cand = _unit(base[col]), _unit(cand[col])
        if u_base != u_cand:
            changes.append({"column": col, "from": u_base, "to": u_cand, "change": "major"})
    return changes


def unit_drift_check(baseline: list, observed: list, low: float = 0.5, high: float = 2.0) -> dict:
    if not baseline or not observed:
        return {"median_ratio": None, "action": "NO_DATA"}
    base_med = statistics.median(baseline)
    if base_med == 0:
        return {"median_ratio": None, "action": "NO_DATA"}
    ratio = statistics.median(observed) / base_med
    action = "BLOCK" if (ratio < low or ratio > high) else "PASS"
    return {"median_ratio": round(ratio, 3), "action": action}