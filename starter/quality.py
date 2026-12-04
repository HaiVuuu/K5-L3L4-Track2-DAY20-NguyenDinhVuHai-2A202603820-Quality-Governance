from lib.types import BatchAction, RuleResult, RuleSpec

_ACTION_RANK: dict[BatchAction, int] = {
    "PASS": 0,
    "WARN": 1,
    "QUARANTINE": 2,
    "HOLD": 3,
}


def summarize_rule(rule: RuleSpec, eligible_count: int, bad_ids: list[str]) -> RuleResult:
    unique_bad = sorted(set(bad_ids))
    if len(unique_bad) > eligible_count:
        raise ValueError(f"bad_ids ({len(unique_bad)}) exceeds eligible_count ({eligible_count})")

    if eligible_count == 0:
        pass_rate = None
        outcome = "NO_DATA"
        action: BatchAction = "WARN" if rule.severity == "WARN" else "HOLD"
    else:
        good = eligible_count - len(unique_bad)
        pass_rate = good / eligible_count
        # Nhân chéo số nguyên để tránh sai số float ở mốc biên (vd: 19/20 vs 95%)
        passed = good * 100 >= rule.threshold * eligible_count
        outcome = "PASS" if passed else "FAIL"
        action = "PASS" if passed else rule.action

    return RuleResult(
        rule_id=rule.rule_id.strip().upper(),
        eligible_count=eligible_count,
        bad_ids=unique_bad,
        pass_rate=pass_rate,
        outcome=outcome,
        severity=rule.severity,
        action=action,
    )


def decide_action(results: list[RuleResult]) -> BatchAction:
    if not results:
        return "PASS"
    return max((r.action for r in results), key=_ACTION_RANK.__getitem__)