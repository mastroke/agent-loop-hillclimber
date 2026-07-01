"""Harness rewrite proposal generation as markdown."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from agent_loop_hillclimber.models import AnalysisResult, HarnessDiff, ProposalDocument
from agent_loop_hillclimber.analysis import analyze_window

DEFAULT_PROPOSALS_DIR = Path("proposals")


def proposals_dir(root: Path | None = None) -> Path:
    return root if root is not None else DEFAULT_PROPOSALS_DIR


def build_harness_diffs(result: AnalysisResult) -> tuple[HarnessDiff, ...]:
    if not result.patterns:
        return (
            HarnessDiff(
                component="prompt",
                summary="No failures detected; keep current prompt guidance.",
                before="  guidance: stable",
                after="  guidance: stable",
            ),
        )

    top = result.patterns[0]
    secondary = result.patterns[1] if len(result.patterns) > 1 else None

    prompt_before = "  retry_policy: implicit"
    prompt_after = (
        "  retry_policy: explicit\n"
        f"  avoid_pattern: {top.signature}\n"
        "  add_checklist: verify before submit"
    )

    grader_before = "  threshold: 0.8"
    grader_after = (
        "  threshold: 0.85\n"
        f"  penalize_signature: {top.signature}\n"
        "  require_evidence: true"
    )

    gate_before = "  allow_partial: true"
    gate_after = "  allow_partial: false\n  require_clean_verification: true"
    if secondary is not None:
        gate_after += f"\n  block_signature: {secondary.signature}"

    return (
        HarnessDiff(
            component="prompt",
            summary=(
                f"Top failure `{top.signature}` occurred {top.count} times across "
                f"{', '.join(top.agent_roles)}. Tighten prompt checklist."
            ),
            before=prompt_before,
            after=prompt_after,
        ),
        HarnessDiff(
            component="grader",
            summary=(
                f"Raise grader sensitivity for `{top.event_type}` failures "
                f"({top.message})."
            ),
            before=grader_before,
            after=grader_after,
        ),
        HarnessDiff(
            component="gate",
            summary="Block merges when verification or gate failures cluster.",
            before=gate_before,
            after=gate_after,
        ),
    )


def build_proposal(result: AnalysisResult) -> ProposalDocument:
    return ProposalDocument(
        generated_at=datetime.now().astimezone(),
        window_start=result.window_start,
        window_end=result.window_end,
        patterns=result.patterns,
        diffs=build_harness_diffs(result),
    )


def proposal_filename(result: AnalysisResult) -> str:
    return f"{result.window_end.isoformat()}-harness-proposal.md"


def write_proposal(
    result: AnalysisResult,
    *,
    output_dir: Path | None = None,
) -> Path:
    proposal = build_proposal(result)
    directory = proposals_dir(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / proposal_filename(result)
    path.write_text(proposal.to_markdown(), encoding="utf-8")
    return path


def analyze_and_propose(
    *,
    since: date,
    until: date,
    traces_root: Path | None = None,
    proposals_root: Path | None = None,
) -> tuple[AnalysisResult, Path]:
    result = analyze_window(since=since, until=until, root=traces_root)
    path = write_proposal(result, output_dir=proposals_root)
    return result, path
