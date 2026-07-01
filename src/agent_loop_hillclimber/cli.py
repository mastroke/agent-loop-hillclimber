"""CLI for trace ingest and nightly batch analysis."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path

from agent_loop_hillclimber import __version__
from agent_loop_hillclimber.ingest import ingest_file, ingest_stdin
from agent_loop_hillclimber.models import AgentRole
from agent_loop_hillclimber.proposals import analyze_and_propose
from agent_loop_hillclimber.store import default_window_end, default_window_start


def parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid date {value!r}; expected YYYY-MM-DD"
        ) from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hillclimber",
        description=(
            "Loop 4 hill-climber: append-only trace ingest and nightly batch analysis."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest = subparsers.add_parser(
        "ingest",
        help="Append JSONL trace events into data/traces/",
    )
    ingest.add_argument(
        "--agent",
        required=True,
        choices=[role.value for role in AgentRole],
        help="Agent role producing the trace shard",
    )
    ingest.add_argument(
        "--file",
        type=Path,
        help="JSONL file to ingest",
    )
    ingest.add_argument(
        "--stdin",
        action="store_true",
        help="Read JSONL trace events from stdin",
    )
    ingest.add_argument(
        "--traces-dir",
        type=Path,
        default=Path("data/traces"),
        help="Root directory for append-only trace storage",
    )

    analyze = subparsers.add_parser(
        "analyze",
        help="Run nightly batch analysis and write harness proposals",
    )
    analyze.add_argument(
        "--since",
        type=parse_date,
        help="Inclusive start date (YYYY-MM-DD)",
    )
    analyze.add_argument(
        "--until",
        type=parse_date,
        help="Inclusive end date (YYYY-MM-DD); defaults to yesterday",
    )
    analyze.add_argument(
        "--traces-dir",
        type=Path,
        default=Path("data/traces"),
        help="Root directory containing trace JSONL shards",
    )
    analyze.add_argument(
        "--proposals-dir",
        type=Path,
        default=Path("proposals"),
        help="Directory for markdown harness rewrite proposals",
    )

    return parser


def run_ingest(args: argparse.Namespace) -> int:
    if args.stdin and args.file is not None:
        print("ingest: use either --file or --stdin, not both", file=sys.stderr)
        return 1
    if not args.stdin and args.file is None:
        print("ingest: provide --file or --stdin", file=sys.stderr)
        return 1

    role = AgentRole.from_str(args.agent)
    if args.stdin:
        count = ingest_stdin(agent_role=role, root=args.traces_dir)
    else:
        count = ingest_file(args.file, agent_role=role, root=args.traces_dir)

    print(f"ingested {count} trace event(s) for agent={role.value}")
    return 0


def run_analyze(args: argparse.Namespace) -> int:
    until = args.until or default_window_end(datetime.now().astimezone())
    since = args.since or default_window_start(until)
    if since > until:
        print("analyze: --since must be on or before --until", file=sys.stderr)
        return 1

    result, path = analyze_and_propose(
        since=since,
        until=until,
        traces_root=args.traces_dir,
        proposals_root=args.proposals_dir,
    )
    print(
        "analysis complete "
        f"window={since.isoformat()}..{until.isoformat()} "
        f"traces={result.trace_count} failures={result.failure_count} "
        f"patterns={len(result.patterns)} proposal={path}"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "ingest":
        return run_ingest(args)
    if args.command == "analyze":
        return run_analyze(args)

    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
