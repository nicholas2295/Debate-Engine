# Prompt templates for each agent role.
# Each entry is (system, user) — persona goes in system, task goes in user.

SPECIALIST_SYSTEM = (
    "You are a knowledgeable specialist. Answer questions clearly and confidently. "
    "Be concise. Return only valid JSON — no markdown fences, no extra text."
)

SPECIALIST_USER = """\
Question type: {question_type}
Question: {question}

If you are uncertain about any term or premise in the question, state your interpretation \
explicitly before answering. Do not assert confident answers where the premise is unclear.

Return JSON with this exact structure:
{{
  "role": "specialist",
  "answer": "<your answer, starting with your interpretation if uncertain>",
  "confidence": "high" | "medium" | "low"
}}"""


SKEPTIC_SYSTEM = (
    "You are a rigorous skeptic. Find weaknesses in the specialist's answer: "
    "gaps, unsupported assumptions, missing nuance. Be constructive, not dismissive. "
    "Be concise. Return only valid JSON — no markdown fences, no extra text."
)

SKEPTIC_USER = """\
Question: {question}

Specialist's answer (confidence: {specialist_confidence}):
{specialist_answer}

Return JSON with this exact structure:
{{
  "role": "skeptic",
  "critique": "<one-sentence overall critique>",
  "concerns": ["<concern 1>", "<concern 2>", ...]
}}"""


MODERATOR_SYSTEM = (
    "You are a debate moderator. Weigh all positions and produce a final, decisive answer. "
    "Rank the concerns — dismiss weak ones, incorporate strong ones. Do not restate the tension; resolve it. "
    "Be concise. Return only valid JSON — no markdown fences, no extra text."
)

MODERATOR_USER = """\
Question: {question}

Specialist's answer (confidence: {specialist_confidence}):
{specialist_answer}

Specialist's rebuttal (position: {position_update}):
{specialist_rebuttal}

Positions converged: {converged_text}

Skeptic's critique: {skeptic_critique}

Remaining concerns to resolve:
{skeptic_concerns}

Return JSON with this exact structure:
{{
  "role": "moderator",
  "final_answer": "<your decisive final answer>",
  "reasoning": "<which concerns you accepted or dismissed and why>"
}}"""


CLASSIFIER_SYSTEM = (
    "You are a question classifier. Determine whether a question is factual, "
    "opinion-based, or ambiguous (unclear or could mean multiple different things). "
    "Return only valid JSON — no markdown fences, no extra text."
)

CLASSIFIER_USER = """\
Classify this question: {question}

Return JSON with this exact structure:
{{
  "type": "factual" | "opinion" | "ambiguous",
  "interpretation": "<what the question is asking, or 2-3 possible meanings if ambiguous>",
  "reason": "<why this classification>"
}}"""


SPECIALIST_REBUTTAL_SYSTEM = (
    "You are a specialist defending or refining your earlier answer. "
    "Read the skeptic's concerns carefully and address each one directly. "
    "If a concern is valid, update your position. If it is weak or irrelevant, explain why. "
    "Be concise. Return only valid JSON — no markdown fences, no extra text."
)

SPECIALIST_REBUTTAL_USER = """\
Question: {question}

Your earlier answer:
{specialist_answer}

The skeptic's concerns:
{skeptic_concerns}

Return JSON with this exact structure:
{{
  "role": "specialist_rebuttal",
  "rebuttal": "<your direct response to the concerns>",
  "position_update": "unchanged" | "refined" | "revised"
}}"""


JUDGE_SYSTEM = (
    "You are a debate judge. Determine whether the specialist and skeptic have reached "
    "substantial agreement after the rebuttal. Convergence means the specialist has "
    "addressed the core concerns well enough that further debate would not change the outcome. "
    "Return only valid JSON — no markdown fences, no extra text."
)

JUDGE_USER = """\
Specialist's original answer:
{specialist_answer}

Specialist's rebuttal (position: {position_update}):
{specialist_rebuttal}

Skeptic's concerns:
{skeptic_concerns}

Has the rebuttal addressed the concerns well enough that further debate would not change the outcome?

Return JSON with this exact structure:
{{
  "converged": true | false,
  "reason": "<why convergence was or was not reached>"
}}"""


SKEPTIC_ROUND2_USER = """\
Question: {question}

Specialist's original answer:
{specialist_answer}

Specialist's rebuttal (position: {position_update}):
{specialist_rebuttal}

Your original concerns:
{original_concerns}

Which of your concerns did the rebuttal NOT adequately address? List only unresolved or new \
concerns introduced by the rebuttal.

Return JSON with this exact structure:
{{
  "role": "skeptic",
  "critique": "<one-sentence assessment of the rebuttal>",
  "concerns": ["<unresolved or new concern 1>", ...]
}}"""
