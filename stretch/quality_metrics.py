from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

from lib.clock import parse_utc

ACTION_LEVEL = {"PASS": 0, "WARN": 1, "QUARANTINE": 2, "HOLD": 3}


def _escape(value: object) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _rule_labels(rule: dict) -> str:
    return f'dimension="{_escape(rule["dimension"])}",rule_id="{_escape(rule["rule_id"])}"'


def render_metrics(rules: list, batch_action: str, finished_at: str) -> str:
    if batch_action not in ACTION_LEVEL:
        raise ValueError(f"Unknown batch_action: {batch_action}")
    finished_epoch = int(parse_utc(finished_at).timestamp())
    ordered = sorted(rules, key=lambda r: r["rule_id"])

    lines = [
        "# HELP n20_quality_rule_pass_ratio Pass ratio of each quality rule (0 to 1).",
        "# TYPE n20_quality_rule_pass_ratio gauge",
    ]
    for r in ordered:
        if r["pass_rate"] is not None:
            lines.append(
                f"n20_quality_rule_pass_ratio{{{_rule_labels(r)}}} {round(r['pass_rate'] / 100, 4)}"
            )

    lines.extend([
        "# HELP n20_quality_rule_eligible_rows Eligible row count evaluated by each quality rule.",
        "# TYPE n20_quality_rule_eligible_rows gauge",
    ])
    for r in ordered:
        lines.append(
            f"n20_quality_rule_eligible_rows{{{_rule_labels(r)}}} {r['eligible_count']}"
        )

    lines.extend([
        "# HELP n20_quality_batch_action_level Severity level of the batch action (0=PASS..3=HOLD).",
        "# TYPE n20_quality_batch_action_level gauge",
        f"n20_quality_batch_action_level {ACTION_LEVEL[batch_action]}",
    ])

    if batch_action in ("PASS", "WARN"):
        lines.extend([
            "# HELP n20_quality_last_success_timestamp_seconds Unix timestamp of the last PASS or WARN batch.",
            "# TYPE n20_quality_last_success_timestamp_seconds gauge",
            f"n20_quality_last_success_timestamp_seconds {finished_epoch}",
        ])

    return "\n".join(lines) + "\n"


def push_metrics(text: str, gateway_url: str, job: str = "n20_quality") -> int:
    parsed = urlparse(gateway_url)
    if parsed.hostname != "127.0.0.1":
        raise ValueError("push_metrics only allows 127.0.0.1")
    url = f"{gateway_url.rstrip('/')}/metrics/job/{quote(job, safe='')}"
    req = Request(
        url,
        data=text.encode("utf-8"),
        method="PUT",
        headers={"Content-Type": "text/plain; version=0.0.4"},
    )
    with urlopen(req, timeout=5) as resp:
        return resp.status