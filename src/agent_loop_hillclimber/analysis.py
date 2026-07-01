"""Nightly batch analysis: cluster failure patterns from traces."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from agent_loop_hillclimber.models import AnalysisResult, FailurePattern, TraceEvent
from agent_loop_hillclimber.store import load_events

FAILURE_EVENT_TYPES = frozenset(
    {
        "failure",
        "verification_failed",
        "gate_failed",
        "grader_failed",
        "error",
    }
)


def normalize_message(message: str) -> str:
    collapsed = re.sub(r"\s+", " ", message.strip().lower())
    collapsed = re.sub(r"\b[0-9a-f]{8,}\b", "<id>", collapsed)
    collapsed = re.sub(r"\b\d+\b", "<n>", collapsed)
    return collapsed[:240]


def failure_message(event: TraceEvent) -> str:
    payload = event.payload
    for key in ("message", "error", "reason", "detail"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    code = payload.get("code")
    if isinstance(code, str) and code.strip():
        return code.strip()
    return event.event_type


def failure_signature(event: TraceEvent) -> str:
    normalized = normalize_message(failure_message(event))
    slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
    slug = slug[:64] or "unknown"
    return f"{event.event_type}:{slug}"


def is_failure_event(event: TraceEvent) -> bool:
    if event.event_type in FAILURE_EVENT_TYPES:
        return True
    status = event.payload.get("status")
    return isinstance(status, str) and status.lower() in {"failed", "failure", "error"}


def cluster_failures(events: list[TraceEvent]) -> tuple[FailurePattern, ...]:
    buckets: dict[str, list[TraceEvent]] = defaultdict(list)
    for event in events:
        if is_failure_event(event):
            buckets[failure_signature(event)].append(event)

    patterns: list[FailurePattern] = []
    for signature, bucket in sorted(
        buckets.items(),
        key=lambda item: (-len(item[1]), item[0]),
    ):
        first = bucket[0]
        roles = tuple(sorted({item.agent_role.value for item in bucket}))
        runs = tuple(sorted({item.run_id for item in bucket}))
        samples = tuple(item.payload for item in bucket[:3])
        patterns.append(
            FailurePattern(
                signature=signature,
                event_type=first.event_type,
                message=failure_message(first),
                count=len(bucket),
                agent_roles=roles,
                run_ids=runs,
                sample_payloads=samples,
            )
        )
    return tuple(patterns)


def analyze_window(
    *,
    since: date,
    until: date,
    root: Path | None = None,
) -> AnalysisResult:
    events = load_events(since=since, until=until, root=root)
    failures = [event for event in events if is_failure_event(event)]
    patterns = cluster_failures(events)
    return AnalysisResult(
        window_start=since,
        window_end=until,
        trace_count=len(events),
        failure_count=len(failures),
        patterns=patterns,
    )
