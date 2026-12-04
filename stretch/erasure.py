from collections import defaultdict, deque

from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.clock import parse_utc


def erasure_plan(assets, source, *, effective_date):
    parse_utc(effective_date)  # Xác thực mốc UTC theo hợp đồng đầu vào
    by_id = {a["id"]: a for a in assets}
    if source not in by_id:
        raise ValueError(f"Unknown source asset: {source}")

    children = defaultdict(set)
    for asset in assets:
        for parent_id in asset.get("parent_ids") or ():
            children[parent_id].add(asset["id"])

    actions = []
    audit = []
    visited = {source}
    queue = deque([source])

    while queue:
        asset_id = queue.popleft()
        for child_id in sorted(children[asset_id]):
            if child_id in by_id and child_id not in visited:
                visited.add(child_id)
                queue.append(child_id)

        asset = by_id[asset_id]
        if not asset.get("contains_customer_id", True):
            continue

        owner = asset.get("owner")
        if not (isinstance(owner, str) and owner.strip()):
            action, reason_code = "escalate", "MISSING_OWNER"
        elif asset.get("legal_hold"):
            action, reason_code = "retain_legal_hold", "LEGAL_HOLD"
        else:
            action, reason_code = "delete", "ERASURE_REQUEST"

        entry = {
            "asset_id": asset_id,
            "action": action,
            "reason_code": reason_code,
            "effective_date": effective_date,
            "owner": owner,
        }
        actions.append(entry)
        audit.append({**entry, "event": "ERASURE_PLANNED"})

    return {"actions": actions, "audit": audit}

if __name__ == "__main__":
    import argparse
    from lib.io import read_json, write_json
    from lib.paths import FIXTURES, RESULTS

    parser = argparse.ArgumentParser(description="Lập kế hoạch xóa dữ liệu theo lineage")
    parser.add_argument("--graph", type=Path, default=FIXTURES / "s8/asset_graph.json")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch/erasure_plan.json")
    args = parser.parse_args()
    graph = read_json(args.graph)
    write_json(args.out, erasure_plan(graph["assets"], graph["source"],
                                    effective_date=graph["effective_date"]))