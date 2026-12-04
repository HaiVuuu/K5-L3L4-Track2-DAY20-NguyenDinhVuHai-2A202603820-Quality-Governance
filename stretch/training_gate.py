from collections import defaultdict

from lib.clock import parse_utc


def check_training(rows):
    future: set[str] = set()
    splits_by_order: dict[str, set[str]] = defaultdict(set)

    for row in rows:
        if parse_utc(row["available_at"]) > parse_utc(row["prediction_at"]):
            future.add(row["feature_id"])
        splits_by_order[row["order_id"]].add(row["split"])

    future_features = sorted(future)
    overlap_orders = sorted(oid for oid, splits in splits_by_order.items() if len(splits) > 1)
    decision = "HOLD" if (future_features or overlap_orders) else "PASS"
    return {
        "decision": decision,
        "future_features": future_features,
        "overlap_orders": overlap_orders,
    }