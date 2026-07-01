# agent-loop-hillclimber

Loop 4 from loopcraft: traces → nightly batch analysis → harness rewrite proposals.

Append-only trace ingest from brain/scout/engineer agents; no always-on local analysis.

## What this repo does

| Component | Command | Output |
|-----------|---------|--------|
| Trace ingest | `hillclimber ingest` | Append-only JSONL under `data/traces/` |
| Batch analysis | `hillclimber analyze` | Failure pattern clusters + markdown proposals under `proposals/` |

This MVP is intentionally lightweight: CLIs you run on demand or from cron — no always-on daemons.

## Quick start

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

Ingest traces from an agent run:

```bash
hillclimber ingest --agent brain --file run.jsonl
# or
cat run.jsonl | hillclimber ingest --agent scout --stdin
```

Run a nightly-style batch pass (defaults to yesterday if no window is given):

```bash
hillclimber analyze --since 2026-06-30 --until 2026-06-30
```

## Architecture boundaries

### In scope (this repo)

- **Append-only trace ingest** — JSONL events from `brain`, `scout`, and `engineer` runs are appended to day/agent shards at `data/traces/YYYY-MM-DD/{role}.jsonl`.
- **Batch analysis CLI** — reads a date window, clusters failure patterns deterministically, and writes harness rewrite proposals.
- **Proposal output** — markdown files in `proposals/` with prompt/grader/gate diff sections for human review.

### Out of scope (MVP)

- **Agent implementations** — brain/scout/engineer agents live elsewhere; they only emit traces consumed here.
- **Always-on analysis** — no background worker or streaming pipeline; schedule `hillclimber analyze` via cron if needed.
- **Auto-apply harness changes** — proposals are review artifacts; deployment of prompt/grader/gate updates is manual.
- **LLM-driven analysis** — first milestone uses deterministic clustering over trace payloads.

## Trace format

Each JSONL line is one event:

```json
{
  "timestamp": "2026-06-30T10:05:00+00:00",
  "agent_role": "brain",
  "run_id": "run-brain-1",
  "event_type": "failure",
  "payload": {"message": "Missing verification checklist", "code": "VERIFY_GAP"}
}
```

Required fields: `run_id`, `event_type`, `payload`. `timestamp` and `agent_role` may be supplied by the ingest CLI (`--agent` fills role; missing timestamps default to ingest time).

Failure-like events (`failure`, `verification_failed`, `gate_failed`, `grader_failed`, `error`, or `payload.status=failed`) are clustered by normalized message signatures during analysis.

## Proposal format

Analysis writes `proposals/{date}-harness-proposal.md` containing:

1. Ranked failure pattern clusters with counts and sample runs
2. Proposed harness diffs for **prompt**, **grader**, and **gate** components

Proposals are diffs for review — not applied automatically.

## Directory layout

```
data/traces/          # append-only ingest store (gitignored)
proposals/            # generated markdown proposals (gitignored)
src/agent_loop_hillclimber/
tests/fixtures/       # sample traces for pytest
```

## Nightly batch (example cron)

```cron
15 2 * * * cd /path/to/agent-loop-hillclimber && hillclimber analyze >> logs/analyze.log 2>&1
```

The analyze command defaults to yesterday when `--until` is omitted.
