from __future__ import annotations

from datetime import date
from pathlib import Path

from agent_loop_hillclimber.cli import main
from agent_loop_hillclimber.proposals import analyze_and_propose


FIXTURES = Path(__file__).parent / "fixtures"


def test_cli_ingest_and_analyze_end_to_end(tmp_path: Path, capsys) -> None:
    traces_dir = tmp_path / "traces"
    proposals_dir = tmp_path / "proposals"

    ingest_code = main(
        [
            "ingest",
            "--agent",
            "brain",
            "--file",
            str(FIXTURES / "sample_traces.jsonl"),
            "--traces-dir",
            str(traces_dir),
        ]
    )
    assert ingest_code == 0
    ingest_out = capsys.readouterr().out
    assert "ingested 4 trace event(s)" in ingest_out

    analyze_code = main(
        [
            "analyze",
            "--since",
            "2026-06-30",
            "--until",
            "2026-06-30",
            "--traces-dir",
            str(traces_dir),
            "--proposals-dir",
            str(proposals_dir),
        ]
    )
    assert analyze_code == 0
    analyze_out = capsys.readouterr().out
    assert "analysis complete" in analyze_out
    assert "patterns=" in analyze_out

    proposal_path = proposals_dir / "2026-06-30-harness-proposal.md"
    assert proposal_path.is_file()
    markdown = proposal_path.read_text(encoding="utf-8")
    assert "# Harness Rewrite Proposal" in markdown
    assert "### Prompt" in markdown
    assert "### Grader" in markdown
    assert "### Gate" in markdown
    assert "```diff" in markdown


def test_analyze_and_propose_writes_markdown(tmp_path: Path) -> None:
    traces_dir = tmp_path / "traces"
    proposals_dir = tmp_path / "proposals"
    main(
        [
            "ingest",
            "--agent",
            "scout",
            "--file",
            str(FIXTURES / "sample_traces.jsonl"),
            "--traces-dir",
            str(traces_dir),
        ]
    )

    result, path = analyze_and_propose(
        since=date(2026, 6, 30),
        until=date(2026, 6, 30),
        traces_root=traces_dir,
        proposals_root=proposals_dir,
    )
    assert result.trace_count == 4
    assert result.failure_count == 3
    assert len(result.patterns) >= 1
    assert path.parent == proposals_dir


def test_ingest_requires_input_source() -> None:
    assert main(["ingest", "--agent", "brain"]) == 1
