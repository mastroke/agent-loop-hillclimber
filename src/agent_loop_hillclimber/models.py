"""Domain models for trace events and analysis artifacts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any


class AgentRole(str, Enum):
    """Trace producer roles in the agent stack."""

    BRAIN = "brain"
    SCOUT = "scout"
    ENGINEER = "engineer"

    @classmethod
    def from_str(cls, value: str) -> AgentRole:
        try:
            return cls(value.lower())
        except ValueError as exc:
            valid = ", ".join(role.value for role in cls)
            raise ValueError(f"Unknown agent role {value!r}; expected one of: {valid}") from exc


@dataclass(frozen=True)
class TraceEvent:
    """One append-only trace record from an agent run."""

    timestamp: datetime
    agent_role: AgentRole
    run_id: str
    event_type: str
    payload: dict[str, Any]
    task_id: str | None = None
    harness_version: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "timestamp": self.timestamp.isoformat(),
            "agent_role": self.agent_role.value,
            "run_id": self.run_id,
            "event_type": self.event_type,
            "payload": self.payload,
        }
        if self.task_id is not None:
            data["task_id"] = self.task_id
        if self.harness_version is not None:
            data["harness_version"] = self.harness_version
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TraceEvent:
        timestamp_raw = data["timestamp"]
        if isinstance(timestamp_raw, str):
            timestamp = datetime.fromisoformat(timestamp_raw)
        else:
            raise ValueError("trace event requires ISO8601 timestamp string")

        return cls(
            timestamp=timestamp,
            agent_role=AgentRole.from_str(str(data["agent_role"])),
            run_id=str(data["run_id"]),
            event_type=str(data["event_type"]),
            payload=dict(data.get("payload") or {}),
            task_id=str(data["task_id"]) if data.get("task_id") is not None else None,
            harness_version=(
                str(data["harness_version"])
                if data.get("harness_version") is not None
                else None
            ),
        )


@dataclass(frozen=True)
class FailurePattern:
    """Clustered failure signature from batch analysis."""

    signature: str
    event_type: str
    message: str
    count: int
    agent_roles: tuple[str, ...]
    run_ids: tuple[str, ...]
    sample_payloads: tuple[dict[str, Any], ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class HarnessDiff:
    """Proposed harness change for one component."""

    component: str
    summary: str
    before: str
    after: str


@dataclass(frozen=True)
class AnalysisResult:
    """Output of a nightly batch pass."""

    window_start: date
    window_end: date
    trace_count: int
    failure_count: int
    patterns: tuple[FailurePattern, ...]


@dataclass(frozen=True)
class ProposalDocument:
    """Harness rewrite proposal rendered as markdown."""

    generated_at: datetime
    window_start: date
    window_end: date
    patterns: tuple[FailurePattern, ...]
    diffs: tuple[HarnessDiff, ...]

    def to_markdown(self) -> str:
        lines = [
            "# Harness Rewrite Proposal",
            "",
            f"- Generated: {self.generated_at.isoformat()}",
            f"- Trace window: {self.window_start.isoformat()} → {self.window_end.isoformat()}",
            f"- Failure patterns: {len(self.patterns)}",
            "",
            "## Failure Pattern Clusters",
            "",
        ]

        if not self.patterns:
            lines.append("_No failure patterns detected in this window._")
            lines.append("")
        else:
            for index, pattern in enumerate(self.patterns, start=1):
                roles = ", ".join(pattern.agent_roles)
                runs = ", ".join(pattern.run_ids[:5])
                if len(pattern.run_ids) > 5:
                    runs = f"{runs}, … (+{len(pattern.run_ids) - 5} more)"
                lines.extend(
                    [
                        f"### {index}. `{pattern.signature}`",
                        "",
                        f"- Event type: `{pattern.event_type}`",
                        f"- Message: {pattern.message}",
                        f"- Occurrences: {pattern.count}",
                        f"- Agents: {roles}",
                        f"- Sample runs: {runs or 'n/a'}",
                        "",
                    ]
                )

        lines.extend(["## Proposed Harness Diffs", ""])
        for diff in self.diffs:
            lines.extend(
                [
                    f"### {diff.component.title()}",
                    "",
                    diff.summary,
                    "",
                    "```diff",
                    f"--- a/harness/{diff.component}.yaml",
                    f"+++ b/harness/{diff.component}.yaml",
                    diff.before,
                    diff.after,
                    "```",
                    "",
                ]
            )

        return "\n".join(lines).rstrip() + "\n"
