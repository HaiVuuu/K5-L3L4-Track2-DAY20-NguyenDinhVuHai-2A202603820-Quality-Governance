from datetime import datetime
from fractions import Fraction
import math
import statistics


def _check_nonneg_finite(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a non-negative finite number")
    return float(value)


def _parse_iso_tz(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("timestamp must be an ISO-8601 string")
    # Hỗ trợ hậu tố Z trên cả Python < 3.11 và 3.11+
    dt = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("timestamp must include timezone info")
    return dt


def volume_check(baseline: int, observed: int, minimum: float = 0.75) -> dict:
    _check_nonneg_finite(baseline, "baseline")
    _check_nonneg_finite(observed, "observed")
    min_val = _check_nonneg_finite(minimum, "minimum")
    if min_val > 1:
        raise ValueError("minimum must be in [0, 1]")
    if baseline == 0:
        return {"volume_ratio": None, "action": "WARN"}
    ratio = observed / baseline
    return {"volume_ratio": ratio, "action": "WARN" if ratio < min_val else "PASS"}


def freshness_check(checked_at: str, latest_published_at: str, max_minutes: float = 15) -> dict:
    if isinstance(max_minutes, bool) or not isinstance(max_minutes, (int, float)) or not math.isfinite(max_minutes) or max_minutes <= 0:
        raise ValueError("max_minutes must be a positive finite number")
    checked = _parse_iso_tz(checked_at)
    latest = _parse_iso_tz(latest_published_at)
    if latest > checked:
        raise ValueError("latest_published_at cannot be after checked_at")
    age_minutes = (checked - latest).total_seconds() / 60
    return {"age_minutes": age_minutes, "action": "WARN" if age_minutes > max_minutes else "PASS"}


def baseline_band(history: list, observed, sensitivity: float = 3, direction: str = "drop") -> dict:
    if not isinstance(history, (list, tuple)) or len(history) < 2:
        raise ValueError("history must contain at least 2 points")
    if isinstance(sensitivity, bool) or not isinstance(sensitivity, (int, float)) or not math.isfinite(sensitivity) or sensitivity <= 0:
        raise ValueError("sensitivity must be a positive finite number")
    if direction not in {"drop", "spike", "both"}:
        raise ValueError("direction must be 'drop', 'spike', or 'both'")
    vals = [_check_nonneg_finite(x, "history item") for x in history]
    obs = _check_nonneg_finite(observed, "observed")

    expected = statistics.mean(vals)
    std = statistics.stdev(vals)
    lower = expected - sensitivity * std
    upper = expected + sensitivity * std
    z_score = None if std == 0 else round((obs - expected) / std, 2)

    if direction == "drop":
        bad = obs < lower
    elif direction == "spike":
        bad = obs > upper
    else:
        bad = obs < lower or obs > upper

    return {
        "expected": round(expected, 2),
        "lower": round(lower, 2),
        "upper": round(upper, 2),
        "z_score": z_score,
        "action": "WARN" if bad else "PASS",
    }


def _batch_share(batch: dict, value: str) -> float:
    if not isinstance(batch, dict):
        raise ValueError("batch must be a dict")
    total = sum(_check_nonneg_finite(v, "count") for v in batch.values())
    if total == 0:
        raise ValueError("batch total must be greater than 0")
    return batch.get(value, 0) / total


def distribution_check(history: list, observed: dict, value: str = "paid", sensitivity: float = 3) -> dict:
    if not isinstance(history, (list, tuple)):
        raise ValueError("history must be a list")
    hist_shares = [_batch_share(b, value) for b in history]
    obs_share = _batch_share(observed, value)
    band = baseline_band(hist_shares, obs_share, sensitivity=sensitivity, direction="both")
    return {"share": round(obs_share, 2), **band}


def slo_check(good: int, total: int, target: float = 0.99) -> dict:
    if isinstance(good, bool) or not isinstance(good, int) or good < 0:
        raise ValueError("good must be a non-negative int")
    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        raise ValueError("total must be a non-negative int")
    if good > total:
        raise ValueError("good cannot exceed total")
    if isinstance(target, bool) or not isinstance(target, (int, float)) or not math.isfinite(target) or not (0 < target < 1):
        raise ValueError("target must be in (0, 1)")
    if total == 0:
        return {"sli": None, "budget_remaining": None, "action": "PASS"}

    sli = good / total
    bad = total - good
    target_frac = Fraction(str(target))
    # Dùng Fraction để tránh sai số float ở biên và khi tính 1 - target (vd: 1 - 0.99)
    budget_remaining = float(1 - Fraction(bad, (1 - target_frac) * total))
    action = "PASS" if Fraction(good, total) >= target_frac else "WARN"
    return {"sli": sli, "budget_remaining": budget_remaining, "action": action}