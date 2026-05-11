import json
import os

# Set MOCK=1 in your shell to run without an API key.
MOCK = os.environ.get("MOCK", "0") == "1"

if not MOCK:
    import anthropic

    api_key = os.environ.get("COMPASS_API_KEY")
    if not api_key:
        raise RuntimeError("Set COMPASS_API_KEY=<your-dqp-key> before running.")

    # SMART_MODEL for quality-critical roles; FAST_MODEL for cheaper classification/judgment.
    SMART_MODEL = os.environ.get("SMART_MODEL", "claude-sonnet-4-6")
    FAST_MODEL = os.environ.get("FAST_MODEL", "claude-haiku-4-5@20251001")

    # Compass LLM is Shopee's Anthropic proxy. Uses auth_token, not api_key.
    client = anthropic.Anthropic(
        auth_token=api_key,
        base_url="http://compass.llm.shopee.io/compass-api/v1",
    )

from app.prompts import (
    CLASSIFIER_SYSTEM, CLASSIFIER_USER,
    SPECIALIST_SYSTEM, SPECIALIST_USER,
    SKEPTIC_SYSTEM, SKEPTIC_USER,
    SPECIALIST_REBUTTAL_SYSTEM, SPECIALIST_REBUTTAL_USER,
    JUDGE_SYSTEM, JUDGE_USER,
    SKEPTIC_ROUND2_USER,
    MODERATOR_SYSTEM, MODERATOR_USER,
)


# --- Mock responses (used when MOCK=1) ---

def _mock_classifier(question: str) -> tuple[dict, None]:
    return {
        "type": "opinion",
        "interpretation": f"[MOCK] Asking for a subjective judgment about '{question}'",
        "reason": "[MOCK] Question asks for a comparison or preference.",
    }, None

def _mock_specialist(question: str) -> tuple[dict, None]:
    return {
        "role": "specialist",
        "answer": f"[MOCK] The answer to '{question}' is nuanced but generally supported by research.",
        "confidence": "medium",
    }, None

def _mock_skeptic(question: str, specialist_answer: str, specialist_confidence: str) -> tuple[dict, None]:
    return {
        "role": "skeptic",
        "critique": "[MOCK] The specialist's answer makes reasonable points but overlooks key counterexamples.",
        "concerns": [
            "The evidence cited may not generalise across contexts.",
            "Long-term effects have not been considered.",
        ],
    }, None

def _mock_specialist_rebuttal(question: str, specialist_answer: str,
                               skeptic_concerns: list) -> tuple[dict, None]:
    return {
        "role": "specialist_rebuttal",
        "rebuttal": "[MOCK] The first concern is valid and I refine my position accordingly. The remaining concerns miss the point of my original answer.",
        "position_update": "refined",
    }, None

def _mock_judge(specialist_answer: str, specialist_rebuttal: str,
                position_update: str, skeptic_concerns: list) -> tuple[dict, None]:
    return {
        "converged": True,
        "reason": "[MOCK] The specialist addressed the core concerns adequately.",
    }, None

def _mock_skeptic_round2(question: str, specialist_answer: str, specialist_rebuttal: str,
                          position_update: str, original_concerns: list) -> tuple[dict, None]:
    return {
        "role": "skeptic",
        "critique": "[MOCK] The rebuttal addressed most concerns but one key issue remains unresolved.",
        "concerns": ["[MOCK] The concern about long-term effects was not addressed."],
    }, None

def _mock_moderator(question: str, specialist_answer: str, specialist_rebuttal: str,
                    position_update: str, specialist_confidence: str,
                    skeptic_critique: str, skeptic_concerns: list,
                    converged: bool) -> tuple[dict, None]:
    return {
        "role": "moderator",
        "final_answer": f"[MOCK] After weighing all positions on '{question}', the most defensible answer accounts for the specialist's rebuttal and the skeptic's valid concerns.",
        "reasoning": "[MOCK] The rebuttal addressed the strongest concern; the remaining ones are minor.",
    }, None


# --- Real Claude call ---

def _call(system: str, user: str, model: str) -> tuple[dict, object]:
    """Send a prompt to Claude and parse the JSON response."""
    message = client.messages.create(
        model=model,
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    raw = message.content[0].text.strip()
    # Strip markdown code fences if the model wraps the JSON despite instructions.
    if raw.startswith("```"):
        parts = raw.split("```")
        raw = parts[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Claude returned invalid JSON: {e}\n\nRaw response:\n{raw}")
    return result, message.usage


# --- Public agent functions ---

def run_classifier(question: str) -> tuple[dict, object]:
    if MOCK:
        return _mock_classifier(question)
    return _call(
        system=CLASSIFIER_SYSTEM,
        user=CLASSIFIER_USER.format(question=question),
        model=FAST_MODEL,
    )


def run_specialist(question: str, question_type: str = "unknown") -> tuple[dict, object]:
    if MOCK:
        return _mock_specialist(question)
    return _call(
        system=SPECIALIST_SYSTEM,
        user=SPECIALIST_USER.format(question=question, question_type=question_type),
        model=SMART_MODEL,
    )


def run_skeptic(question: str, specialist_answer: str, specialist_confidence: str) -> tuple[dict, object]:
    if MOCK:
        return _mock_skeptic(question, specialist_answer, specialist_confidence)
    return _call(
        system=SKEPTIC_SYSTEM,
        user=SKEPTIC_USER.format(
            question=question,
            specialist_answer=specialist_answer,
            specialist_confidence=specialist_confidence,
        ),
        model=FAST_MODEL,
    )


def run_specialist_rebuttal(question: str, specialist_answer: str,
                             skeptic_concerns: list) -> tuple[dict, object]:
    if MOCK:
        return _mock_specialist_rebuttal(question, specialist_answer, skeptic_concerns)
    concerns_text = "\n".join(f"- {c}" for c in skeptic_concerns)
    return _call(
        system=SPECIALIST_REBUTTAL_SYSTEM,
        user=SPECIALIST_REBUTTAL_USER.format(
            question=question,
            specialist_answer=specialist_answer,
            skeptic_concerns=concerns_text,
        ),
        model=SMART_MODEL,
    )


def run_convergence_judge(specialist_answer: str, specialist_rebuttal: str,
                          position_update: str, skeptic_concerns: list) -> tuple[dict, object]:
    if MOCK:
        return _mock_judge(specialist_answer, specialist_rebuttal, position_update, skeptic_concerns)
    concerns_text = "\n".join(f"- {c}" for c in skeptic_concerns)
    return _call(
        system=JUDGE_SYSTEM,
        user=JUDGE_USER.format(
            specialist_answer=specialist_answer,
            specialist_rebuttal=specialist_rebuttal,
            position_update=position_update,
            skeptic_concerns=concerns_text,
        ),
        model=FAST_MODEL,
    )


def run_skeptic_round2(question: str, specialist_answer: str, specialist_rebuttal: str,
                       position_update: str, original_concerns: list) -> tuple[dict, object]:
    if MOCK:
        return _mock_skeptic_round2(question, specialist_answer, specialist_rebuttal,
                                    position_update, original_concerns)
    concerns_text = "\n".join(f"- {c}" for c in original_concerns)
    return _call(
        system=SKEPTIC_SYSTEM,
        user=SKEPTIC_ROUND2_USER.format(
            question=question,
            specialist_answer=specialist_answer,
            specialist_rebuttal=specialist_rebuttal,
            position_update=position_update,
            original_concerns=concerns_text,
        ),
        model=FAST_MODEL,
    )


def run_moderator(question: str, specialist_answer: str, specialist_rebuttal: str,
                  position_update: str, specialist_confidence: str,
                  skeptic_critique: str, skeptic_concerns: list,
                  converged: bool) -> tuple[dict, object]:
    if MOCK:
        return _mock_moderator(question, specialist_answer, specialist_rebuttal,
                               position_update, specialist_confidence,
                               skeptic_critique, skeptic_concerns, converged)
    concerns_text = "\n".join(f"- {c}" for c in skeptic_concerns)
    return _call(
        system=MODERATOR_SYSTEM,
        user=MODERATOR_USER.format(
            question=question,
            specialist_answer=specialist_answer,
            specialist_rebuttal=specialist_rebuttal,
            position_update=position_update,
            specialist_confidence=specialist_confidence,
            skeptic_critique=skeptic_critique,
            skeptic_concerns=concerns_text,
            converged_text="Yes" if converged else "No",
        ),
        model=SMART_MODEL,
    )
