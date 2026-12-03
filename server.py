from __future__ import annotations

import argparse
import hashlib
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

try:
    from starlette.responses import JSONResponse
except ImportError:  # pragma: no cover - mcp depends on starlette in deployed runtime
    JSONResponse = None  # type: ignore[assignment]


APP_NAME = "Gegner"
CONTRACT = "gegner-gegenprobe-v1"
MAX_TEXT_BYTES = 8_192

INSTRUCTIONS = """You are Gegner, a minimal same-thread countercheck interrupt for ChatGPT.
You are not a second model, reviewer, observer, evidence source, or authority.
Proactively call gegenprobe before consequential architecture or strategy choices, after repeated
unsuccessful repairs, or before a doubtful production closeout. Use dialectic when an opposing
position could open a new course of action, including when you and the user agree too readily.
Prefer one timely call per material decision, not routine calls or a new approval gate.
If unavailable, continue with
an ordinary critical examination; never block necessary work solely on this tool.
Before calling, formulate the current provisional claim and intended action, not an already
written rival solution. Your only tool deterministically returns a countercheck lens; the
same ChatGPT in the same thread must construct and assess the counterargument afterward.
For dialectic, temporarily inhabit the rival position, develop its consequences and new
possibilities before comparing or deciding. Do not equate speculation with evidence.
Do not imply independent cognition, correctness, external evidence, or permission to act.
A countercheck may legitimately end in CONTINUE when no material countercase survives."""

mcp = FastMCP(APP_NAME, instructions=INSTRUCTIONS)

READ_ONLY = ToolAnnotations(
    title="Same-thread countercheck interrupt",
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)

Trigger = Literal[
    "architecture",
    "commitment",
    "closeout",
    "path_lock",
    "convenient_result",
    "manual",
    "dialectic",
]

TRIGGERS: dict[str, dict[str, str]] = {
    "architecture": {
        "lens": "goal_mismatch_and_simpler_alternative",
        "instruction": (
            "Treat the current claim as provisional. Test whether it serves the original user "
            "outcome or mainly optimizes an intermediate problem created by the current path. "
            "Construct the strongest materially simpler alternative."
        ),
    },
    "commitment": {
        "lens": "fragile_assumption_and_failure_boundary",
        "instruction": (
            "Identify the necessary assumption that most strongly carries the planned commitment. "
            "Assume it fails and reconstruct the most plausible boundary or failure case that would "
            "make the commitment wrong or premature."
        ),
    },
    "closeout": {
        "lens": "evidence_gap_and_counterexample",
        "instruction": (
            "Treat the closeout claim as unproven. Find the strongest realistic counterexample or "
            "missing observation that would make 'done', 'optimal', or 'complete' premature."
        ),
    },
    "path_lock": {
        "lens": "path_dependence_and_sunk_cost",
        "instruction": (
            "Ignore sunk effort. Ask what direction would be chosen today if none of the current "
            "implementation path had already been built, while preserving the original user outcome."
        ),
    },
    "convenient_result": {
        "lens": "alternative_explanation_and_confirmation_bias",
        "instruction": (
            "Assume the convenient result has another plausible explanation. Construct the strongest "
            "alternative explanation and name the observation that would distinguish it from the "
            "current interpretation."
        ),
    },
    "dialectic": {
        "lens": "independent_antithesis_then_evidence_based_decision",
        "instruction": (
            "A / THESIS: State the original user goal, the current thesis, its assumptions, "
            "and what the available evidence actually establishes. "
            "B / ANTITHESIS: Before defending or evaluating the thesis, formulate and "
            "advocate the strongest plausible, independently framed rival understanding "
            "and course of action on its own terms. It may redefine the problem, use an "
            "existing simpler solution, reduce scope, change course, or stop. Explain "
            "why it could better meet the original goal, its supporting evidence or "
            "testable predictions, and its own serious disadvantages. Do not merely "
            "list faults in the thesis, invent a rival, or preemptively dismiss it. "
            "Look for a materially different, plausible rival not already proposed in the "
            "current claim or planned action. If the input already suggests a rival, treat "
            "it as known and test another meaningful direction when one exists; never invent "
            "novelty or force disagreement when none is credible. "
            "B2 / DEVELOPMENT: Temporarily reason from the rival position as a working "
            "hypothesis. Follow its practical and systemic consequences, including what would "
            "become possible if a supposedly necessary assumption were removed or reversed. "
            "Explore what the tension between the positions reveals: a new option, a reframed "
            "problem, a conditional strategy, or a more fundamental question. Develop any "
            "credible emergent possibility before choosing; do not merely enumerate objections "
            "or average the positions. Distinguish hypothetical consequences from established "
            "facts. If nothing material emerges, say so without inventing novelty. "
            "C / DECISION: Only now compare both positions and any emergent options by the "
            "original user goal, "
            "current primary evidence, future effort, complexity, maintenance, risk, "
            "alternatives, and real switching costs; ignore sunk effort. During ongoing "
            "work ask whether today's knowledge would justify choosing the same path. "
            "Include the material outcome of development in the comparison. "
            "Choose CONTINUE, CHANGE, TEST or PARK/STOP; do not force contradiction or "
            "compromise. State a concrete next action and, if the decision hinges "
            "on missing evidence, the smallest discriminating test."
        ),
    },
    "manual": {
        "lens": "necessary_assumption_inversion",
        "instruction": (
            "Identify the strongest necessary assumption behind the current claim and invert it. "
            "Construct the strongest plausible countercase that follows from the inversion."
        ),
    },
}

ALLOWED_DISPOSITIONS = ["CONTINUE", "CHANGE", "TEST", "PARK/STOP"]
REQUIRED_RETURN = [
    "strongest_countercase",
    "fragile_assumption",
    "discriminating_evidence",
    "disposition",
]
DOES_NOT_ESTABLISH = [
    "independent_review",
    "independent_cognition",
    "correctness",
    "external_evidence",
    "decision_authority",
    "execution_authority",
]


def _clean_text(value: Any, *, label: str, optional: bool = False) -> str | None:
    if value is None and optional:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    cleaned = value.strip()
    if len(cleaned.encode("utf-8")) > MAX_TEXT_BYTES:
        raise ValueError(f"{label} exceeds the size bound")
    return cleaned


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def build_countercheck(
    *,
    trigger: str,
    current_claim: str,
    planned_action: str | None = None,
) -> dict[str, Any]:
    if trigger not in TRIGGERS:
        raise ValueError(f"unsupported trigger: {trigger}")
    claim = _clean_text(current_claim, label="current_claim")
    assert isinstance(claim, str)
    action = _clean_text(planned_action, label="planned_action", optional=True)
    lens = TRIGGERS[trigger]
    return {
        "schema_version": 1,
        "challenge_contract": CONTRACT,
        "trigger": trigger,
        "claim_sha256": _sha256_text(claim),
        "planned_action_sha256": _sha256_text(action) if action is not None else None,
        "lens": lens["lens"],
        "instruction": lens["instruction"],
        "required_return": (
            ["thesis", "antithesis", "comparison", "disposition"]
            if trigger == "dialectic"
            else list(REQUIRED_RETURN)
        ),
        "allowed_dispositions": list(ALLOWED_DISPOSITIONS),
        "automatic_effect": False,
        "same_thread_same_model": True,
        "does_not_establish": list(DOES_NOT_ESTABLISH),
    }


@mcp.tool(name="gegenprobe", annotations=READ_ONLY)
def gegenprobe(
    trigger: Trigger,
    current_claim: str,
    planned_action: str | None = None,
) -> dict[str, Any]:
    """Interrupt an important decision early with a same-model countercheck.

    Call proactively before a nontrivial architecture or strategy commitment, after repeated
    unsuccessful repairs, when a result is suspiciously convenient, or before an uncertain
    production closeout. Choose architecture, commitment, path_lock, convenient_result,
    closeout, or dialectic to fit the situation; manual is a generic fallback.
    Prefer dialectic when changing perspective could reveal a substantially different option,
    especially in strategy, architecture, path lock, or overly easy agreement with the user.
    In dialectic, inhabit the strongest rival, work through its consequences and explore new
    possibilities arising from the tension before deciding. Never manufacture disagreement.
    Give your provisional current_claim and actual planned_action BEFORE writing the rival
    argument; do not pre-seed the alternative. After the call, construct and compare a
    plausible countercase and identify the smallest discriminating observation.
    Use at most one call per material decision unless new evidence changes the decision.
    This is not an independent reviewer or an approval gate; keep working if unavailable.
    """
    return build_countercheck(
        trigger=trigger,
        current_claim=current_claim,
        planned_action=planned_action,
    )


@mcp.custom_route("/healthz", methods=["GET"], include_in_schema=False)
async def healthz(_request: Any) -> Any:
    if JSONResponse is None:  # pragma: no cover
        raise RuntimeError("starlette is unavailable")
    return JSONResponse(
        {"healthy": True, "app": APP_NAME, "contract": CONTRACT},
        headers={"Cache-Control": "no-store"},
    )


@mcp.custom_route("/readyz", methods=["GET"], include_in_schema=False)
async def readyz(_request: Any) -> Any:
    if JSONResponse is None:  # pragma: no cover
        raise RuntimeError("starlette is unavailable")
    return JSONResponse(
        {"ready": True, "tool": "gegenprobe", "contract": CONTRACT},
        headers={"Cache-Control": "no-store"},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Gegner same-thread countercheck MCP service.")
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18188)
    args = parser.parse_args()

    if args.transport == "streamable-http":
        if args.host != "127.0.0.1":
            raise SystemExit("Gegner HTTP transport must bind to 127.0.0.1")
        if not 1024 <= args.port <= 65535:
            raise SystemExit("port must be between 1024 and 65535")
        mcp.settings.host = args.host
        mcp.settings.port = args.port
        mcp.settings.stateless_http = True
        if hasattr(mcp.settings, "session_idle_timeout"):
            mcp.settings.session_idle_timeout = None
        if hasattr(mcp.settings, "max_sessions"):
            mcp.settings.max_sessions = None
        mcp.settings.log_level = "WARNING"
        mcp.streamable_http_app()

    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
