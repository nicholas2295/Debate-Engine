"""
Schema tests for mock mode. Run with: MOCK=1 pytest tests/
These confirm each agent returns the expected keys without spending API tokens.
"""
import os
import pytest

os.environ["MOCK"] = "1"

from app.agents import (
    run_classifier,
    run_specialist,
    run_skeptic,
    run_specialist_rebuttal,
    run_convergence_judge,
    run_skeptic_round2,
    run_moderator,
)

QUESTION = "Is remote work better than office work?"


def test_classifier_schema():
    result, usage = run_classifier(QUESTION)
    assert result["type"] in ("factual", "opinion", "ambiguous")
    assert isinstance(result["interpretation"], str) and result["interpretation"]
    assert isinstance(result["reason"], str) and result["reason"]
    assert usage is None


def test_specialist_schema():
    result, usage = run_specialist(QUESTION)
    assert result["role"] == "specialist"
    assert isinstance(result["answer"], str) and result["answer"]
    assert result["confidence"] in ("high", "medium", "low")
    assert usage is None


def test_skeptic_schema():
    result, usage = run_skeptic(
        question=QUESTION,
        specialist_answer="Remote work is better.",
        specialist_confidence="medium",
    )
    assert result["role"] == "skeptic"
    assert isinstance(result["critique"], str) and result["critique"]
    assert isinstance(result["concerns"], list) and len(result["concerns"]) > 0
    assert usage is None


def test_specialist_rebuttal_schema():
    result, usage = run_specialist_rebuttal(
        question=QUESTION,
        specialist_answer="Remote work is better for focused tasks.",
        skeptic_concerns=["Ignores collaboration needs.", "No data cited."],
    )
    assert result["role"] == "specialist_rebuttal"
    assert isinstance(result["rebuttal"], str) and result["rebuttal"]
    assert result["position_update"] in ("unchanged", "refined", "revised")
    assert usage is None


def test_convergence_judge_schema():
    result, usage = run_convergence_judge(
        specialist_answer="Remote work is better for focused tasks.",
        specialist_rebuttal="I refined: better for focused tasks, not all tasks.",
        position_update="refined",
        skeptic_concerns=["Ignores collaboration needs.", "No data cited."],
    )
    assert isinstance(result["converged"], bool)
    assert isinstance(result["reason"], str) and result["reason"]
    assert usage is None


def test_skeptic_round2_schema():
    result, usage = run_skeptic_round2(
        question=QUESTION,
        specialist_answer="Remote work is better for focused tasks.",
        specialist_rebuttal="I refined: better for focused tasks, not all tasks.",
        position_update="refined",
        original_concerns=["Ignores collaboration needs.", "No data cited."],
    )
    assert result["role"] == "skeptic"
    assert isinstance(result["critique"], str) and result["critique"]
    assert isinstance(result["concerns"], list)
    assert usage is None


def test_moderator_schema():
    result, usage = run_moderator(
        question=QUESTION,
        specialist_answer="Remote work is better.",
        specialist_rebuttal="I stand by my answer; the concerns are minor.",
        position_update="unchanged",
        specialist_confidence="medium",
        skeptic_critique="The claim is too broad.",
        skeptic_concerns=["Ignores collaboration needs.", "No data cited."],
        converged=True,
    )
    assert result["role"] == "moderator"
    assert isinstance(result["final_answer"], str) and result["final_answer"]
    assert isinstance(result["reasoning"], str) and result["reasoning"]
    assert usage is None


def test_orchestrator_returns_full_result():
    from app.orchestrator import run_debate
    result, usages = run_debate(QUESTION)
    assert result is not None
    assert result["question_type"] in ("factual", "opinion", "ambiguous")
    assert "specialist" in result
    assert "skeptic" in result
    assert "specialist_rebuttal" in result
    assert "converged" in result
    assert "moderator" in result


def test_orchestrator_convergence_skips_round2():
    from app.orchestrator import run_debate
    # Mock judge always returns converged=True, so round 2 must be None.
    result, usages = run_debate(QUESTION)
    assert result is not None
    assert result["converged"] is True
    assert result["skeptic_round2"] is None
