from app.agents import (
    run_classifier, run_specialist, run_skeptic,
    run_specialist_rebuttal, run_convergence_judge,
    run_skeptic_round2, run_moderator,
)


def run_debate(question: str) -> tuple[dict, list] | tuple[None, None]:
    """
    Run the V2 debate flow. Returns (None, None) if the question is ambiguous.
    Otherwise returns (result_dict, usages_list).
    Flow: Classifier -> Specialist -> Skeptic -> Rebuttal -> Judge
          -> if converged: Moderator
          -> if diverged:  Skeptic Round 2 -> Moderator
    """
    print("\n[Classifying question...]")
    classification, u0 = run_classifier(question)

    if classification.get("type") == "ambiguous":
        print("\nYour question is ambiguous. Possible interpretations:")
        print(f"  {classification.get('interpretation', '')}")
        print("\nPlease clarify and rerun.")
        return None, None

    question_type = classification.get("type", "unknown")

    print("\n[Specialist]")
    specialist, u1 = run_specialist(question, question_type=question_type)
    specialist_confidence = specialist.get("confidence", "unknown")

    print("\n[Skeptic]")
    skeptic, u2 = run_skeptic(
        question=question,
        specialist_answer=specialist.get("answer", ""),
        specialist_confidence=specialist_confidence,
    )

    print("\n[Specialist Rebuttal]")
    rebuttal, u3 = run_specialist_rebuttal(
        question=question,
        specialist_answer=specialist.get("answer", ""),
        skeptic_concerns=skeptic.get("concerns", []),
    )

    print("\n[Convergence Check]")
    judge, u4 = run_convergence_judge(
        specialist_answer=specialist.get("answer", ""),
        specialist_rebuttal=rebuttal.get("rebuttal", ""),
        position_update=rebuttal.get("position_update", "unchanged"),
        skeptic_concerns=skeptic.get("concerns", []),
    )

    converged = judge.get("converged", True)
    skeptic2 = None
    u5 = None

    if not converged:
        print("\n[Skeptic — Round 2]")
        skeptic2, u5 = run_skeptic_round2(
            question=question,
            specialist_answer=specialist.get("answer", ""),
            specialist_rebuttal=rebuttal.get("rebuttal", ""),
            position_update=rebuttal.get("position_update", "unchanged"),
            original_concerns=skeptic.get("concerns", []),
        )

    print("\n[Moderator]")
    final_concerns = skeptic2.get("concerns", []) if skeptic2 else skeptic.get("concerns", [])
    moderator, u6 = run_moderator(
        question=question,
        specialist_answer=specialist.get("answer", ""),
        specialist_rebuttal=rebuttal.get("rebuttal", ""),
        position_update=rebuttal.get("position_update", "unchanged"),
        specialist_confidence=specialist_confidence,
        skeptic_critique=skeptic.get("critique", ""),
        skeptic_concerns=final_concerns,
        converged=converged,
    )

    result = {
        "question": question,
        "question_type": question_type,
        "specialist": specialist,
        "skeptic": skeptic,
        "specialist_rebuttal": rebuttal,
        "converged": converged,
        "convergence_reason": judge.get("reason", ""),
        "skeptic_round2": skeptic2,
        "moderator": moderator,
    }
    usages = [u for u in [u0, u1, u2, u3, u4, u5, u6] if u is not None]
    return result, usages
