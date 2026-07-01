"""Append-only trace storage under data/traces/."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

from agent_loop_hillclimber.models import AgentRole, TraceEvent


DEFAULT_TRACES_DIR = Path("data/traces")


def traces_dir(root: Path | None = None) -> Path:
    return root if root is not None else DEFAULT_TRACES_DIR


def trace_file_path(
    event: TraceEvent,
    *,
    root: Path | None = None,
) -> Path:
    day = event.timestamp.date().isoformat()
    return traces_dir(root) / day / f"{event.agent_role.value}.jsonl"


def append_event(event: TraceEvent, *, root: Path | None = None) -> Path:
    """Append one trace event to the role/day JSONL shard."""
    path = trace_file_path(event, root=root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event.to_dict(), sort_keys=True))
        handle.write("\n")
    return path


def append_events(events: list[TraceEvent], *, root: Path | None = None) -> list[Path]:
    paths: list[Path] = []
    for event in events:
        paths.append(append_event(event, root=root))
    return paths


def iter_trace_files(
    *,
    since: date,
    until: date,
    root: Path | None = None,
) -> list[Path]:
    """List JSONL trace files within an inclusive date window."""
    base = traces_dir(root)
    if not base.exists():
        return []

    files: list[Path] = []
    current = since
    while current <= until:
        day_dir = base / current.isoformat()
        if day_dir.is_dir():
            files.extend(sorted(day_dir.glob("*.jsonl")))
        current += timedelta(days=1)
    return files


def load_events(
    *,
    since: date,
    until: date,
    root: Path | None = None,
) -> list[TraceEvent]:
    events: list[TraceEvent] = []
    for path in iter_trace_files(since=since, until=until, root=root):
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    data = json.loads(stripped)
                    event = TraceEvent.from_dict(data)
                except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
                    raise ValueError(
                        f"Invalid trace record in {path} line {line_number}: {exc}"
                    ) from exc
                event_day = event.timestamp.date()
                if since <= event_day <= until:
                    events.append(event)
    events.sort(key=lambda item: item.timestamp)
    return events


def event_date(event: TraceEvent) -> date:
    return event.timestamp.date()


def default_window_end(reference: datetime | None = None) -> date:
    moment = reference or datetime.now()
    return moment.date() - timedelta(days=1)


def default_window_start(end: date, *, days: int = 1) -> date:
    return end - timedelta(days=days - 1)
