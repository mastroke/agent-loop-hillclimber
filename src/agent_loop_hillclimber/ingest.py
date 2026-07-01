"""Append-only trace ingest from agent runs."""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any, TextIO

from agent_loop_hillclimber.models import AgentRole, TraceEvent
from agent_loop_hillclimber.store import append_events


class IngestError(ValueError):
    """Raised when ingest input cannot be parsed."""


def parse_trace_line(
    line: str,
    *,
    agent_role: AgentRole,
    default_timestamp: datetime | None = None,
) -> TraceEvent:
    stripped = line.strip()
    if not stripped:
        raise IngestError("empty line")

    try:
        data: dict[str, Any] = json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise IngestError(f"invalid JSON: {exc}") from exc

    if "agent_role" not in data:
        data = {**data, "agent_role": agent_role.value}

    if "timestamp" not in data:
        moment = default_timestamp or datetime.now().astimezone()
        data = {**data, "timestamp": moment.isoformat()}

    try:
        return TraceEvent.from_dict(data)
    except (KeyError, TypeError, ValueError) as exc:
        raise IngestError(str(exc)) from exc


def parse_trace_lines(
    lines: Iterable[str],
    *,
    agent_role: AgentRole,
    default_timestamp: datetime | None = None,
) -> list[TraceEvent]:
    events: list[TraceEvent] = []
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            events.append(
                parse_trace_line(
                    line,
                    agent_role=agent_role,
                    default_timestamp=default_timestamp,
                )
            )
        except IngestError as exc:
            raise IngestError(f"line {line_number}: {exc}") from exc
    return events


def ingest_file(
    path: Path,
    *,
    agent_role: AgentRole,
    root: Path | None = None,
) -> int:
    lines = path.read_text(encoding="utf-8").splitlines()
    events = parse_trace_lines(lines, agent_role=agent_role)
    append_events(events, root=root)
    return len(events)


def ingest_stream(
    stream: TextIO,
    *,
    agent_role: AgentRole,
    root: Path | None = None,
) -> int:
    events = parse_trace_lines(stream, agent_role=agent_role)
    append_events(events, root=root)
    return len(events)


def ingest_stdin(*, agent_role: AgentRole, root: Path | None = None) -> int:
    return ingest_stream(sys.stdin, agent_role=agent_role, root=root)
