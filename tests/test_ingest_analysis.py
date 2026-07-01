from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from agent_loop_hillclimber.analysis import (
    cluster_failures,
    failure_signature,
    is_failure_event,
)
from agent_loop_hillclimber.ingest import IngestError, parse_trace_line
from agent_loop_hillclimber.models import AgentRole, TraceEvent
from agent_loop_hillclimber.store import append_event, load_events


def make_event(
    *,
    event_type: str = "failure",
    message: str = "Missing verification checklist",
    agent: AgentRole = AgentRole.BRAIN,
    run_id: str = "run-1",
) -> TraceEvent:
    return TraceEvent(
        timestamp=datetime(2026, 6, 30, 12, 0, tzinfo=timezone.utc),
        agent_role=agent,
        run_id=run_id,
        event_type=event_type,
        payload={"message": message},
    )


def test_parse_trace_line_injects_agent_and_timestamp() -> None:
    event = parse_trace_line(
        '{"run_id": "r1", "event_type": "plan", "payload": {}}',
        agent_role=AgentRole.SCOUT,
        default_timestamp=datetime(2026, 6, 30, 9, 0, tzinfo=timezone.utc),
    )
    assert event.agent_role is AgentRole.SCOUT
    assert event.run_id == "r1"
    assert event.timestamp.year == 2026


def test_parse_trace_line_rejects_invalid_json() -> None:
    with pytest.raises(IngestError, match="invalid JSON"):
        parse_trace_line("{bad", agent_role=AgentRole.BRAIN)


def test_append_and_load_events_round_trip(tmp_path: Path) -> None:
    event = make_event(agent=AgentRole.ENGINEER, run_id="run-engineer-1")
    append_event(event, root=tmp_path)

    loaded = load_events(since=date(2026, 6, 30), until=date(2026, 6, 30), root=tmp_path)
    assert len(loaded) == 1
    assert loaded[0].run_id == "run-engineer-1"
    assert loaded[0].agent_role is AgentRole.ENGINEER


def test_is_failure_event_detects_status_and_types() -> None:
    assert is_failure_event(make_event(event_type="failure"))
    assert is_failure_event(
        TraceEvent(
            timestamp=datetime(2026, 6, 30, tzinfo=timezone.utc),
            agent_role=AgentRole.BRAIN,
            run_id="r",
            event_type="tool_call",
            payload={"status": "failed"},
        )
    )
    assert not is_failure_event(
        TraceEvent(
            timestamp=datetime(2026, 6, 30, tzinfo=timezone.utc),
            agent_role=AgentRole.BRAIN,
            run_id="r",
            event_type="plan",
            payload={"status": "ok"},
        )
    )


def test_cluster_failures_groups_by_signature() -> None:
    events = [
        make_event(agent=AgentRole.BRAIN, run_id="r1"),
        make_event(agent=AgentRole.SCOUT, run_id="r2"),
        make_event(
            agent=AgentRole.ENGINEER,
            run_id="r3",
            message="tests did not pass",
            event_type="gate_failed",
        ),
    ]
    patterns = cluster_failures(events)
    assert len(patterns) == 2
    assert patterns[0].count == 2
    assert failure_signature(events[0]) == failure_signature(events[1])
