# Debate Engine V2 — Rebuttal Round Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a full rebuttal round (Classifier → Specialist → Skeptic → Specialist Rebuttal → Convergence Judge → [Skeptic Round 2] → Moderator) with question preprocessing, two model tiers, and a clean `--json` flag.

**Architecture:** All changes stay within the existing 4-file structure (agents.py, prompts.py, orchestrator.py, main.py). Four new agent functions are added to agents.py; four new prompt pairs go in prompts.py. The orchestrator is rewritten to drive the new branching flow. No new source files.

**Tech Stack:** Python 3.14, anthropic SDK, pytest. Compass LLM proxy at `http://compass.llm.shopee.io/compass-api/v1`.

---

## File Map

| File | What changes |
|------|-------------|
| `app/prompts.py` | 4 new (system, user) pairs: classifier, specialist_rebuttal, judge, skeptic_round2. Update SPECIALIST_USER (add question_type/interpretation). Update MODERATOR_USER (add rebuttal, position_update, converged). |
| `app/agents.py` | `_call()` gains `model` param, drops streaming. SMART_MODEL/FAST_MODEL replace DEBATE_MODEL. 4 new mock functions + 4 new agent functions. Update existing agent functions to pass model. Update `run_moderator` signature. |
| `app/orchestrator.py` | Full rewrite: V2 branching flow, returns `(None, None)` on ambiguous. |
| `app/main.py` | Add `argparse` for `--json`. Update display for rebuttal, convergence, round 2 sections. Handle `(None, None)` return. |
| `tests/test_agents.py` | 4 new schema tests for new agents. Update moderator test (new signature). Add orchestrator convergence short-circuit test. |

---

## Task 1: Replace streaming with buffered call; add two model constants

**Files:**
- Modify: `app/agents.py`

The current `_call()` streams tokens to stdout (showing JSON fences). Replace with a plain `client.messages.create()` call that buffers silently. Add `SMART_MODEL` and `FAST_MODEL` constants. Add `model` param to `_call()`. Update all three existing `run_*` functions to pass the correct model tier.

- [ ] **Step 1: Verify baseline — existing tests pass before touching anything**

```bash
cd /path/to/debate-engine
source .venv/bin/activate
MOCK=1 python -m pytest tests/test_agents.py -v
```
Expected: 3 passed.

- [ ] **Step 2: Replace the body of `_call()` and update constants in `app/agents.py`**

Replace the entire `agents.py` block from `if not MOCK:` through the end of `_call()` with:

```python
if not MOCK:
    import anthropic

    api_key = os.environ.get("COMPASS_API_KEY")
    if not api_key:
        raise RuntimeError("Set COMPASS_API_KEY=<your-dqp-key> before running.")

    SMART_MODEL = os.environ.get("SMART_MODEL", "claude-sonnet-4-6")
    FAST_MODEL = os.environ.get("FAST_MODEL", "claude-haiku-4-5@20251001")

    client = anthropic.Anthropic(
        auth_token=api_key,
        base_url="http://compass.llm.shopee.io/compass-api/v1",
    )
```

Replace `_call()` with:

```python
def _call(system: str, user: str, model: str) -> tuple[dict, object]:
    """Send a prompt to Claude and parse the JSON response."""
    message = client.messages.create(
        model=model,
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    raw = message.content[0].text.strip()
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
```

- [ ] **Step 3: Update the three existing agent functions to pass model**

```python
def run_specialist(question: str) -> tuple[dict, object]:
    if MOCK:
        return _mock_specialist(question)
    return _call(
        system=SPECIALIST_SYSTEM,
        user=SPECIALIST_USER.format(question=question),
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
```

- [ ] **Step 4: Update `_mock_moderator` signature to match**

```python
def _mock_moderator(question: str, specialist_answer: str, specialist_rebuttal: str,
                    position_update: str, specialist_confidence: str,
                    skeptic_critique: str, skeptic_concerns: list,
                    converged: bool) -> tuple[dict, None]:
    return {
        "role": "moderator",
        "final_answer": f"[MOCK] After weighing all positions on '{question}', the most defensible answer accounts for the specialist's rebuttal and the skeptic's valid concerns.",
        "reasoning": "[MOCK] The rebuttal addressed the strongest concern; the remaining ones are minor.",
    }, None
```

- [ ] **Step 5: Run tests**

```bash
MOCK=1 python -m pytest tests/test_agents.py -v
```
Expected: 3 passed. (Moderator test will now fail because its call signature changed — fix in Task 6.)

Note: if moderator test fails here, comment it out temporarily and restore it in Task 6.

- [ ] **Step 6: Commit**

```bash
git add app/agents.py
git commit -m "refactor: replace streaming with buffered call; split into SMART/FAST model tiers"
```

---

## Task 2: Add classifier (prompts + agent + test)

**Files:**
- Modify: `app/prompts.py`
- Modify: `app/agents.py`
- Modify: `tests/test_agents.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/test_agents.py`:

```python
from app.agents import run_classifier  # add to imports at top

def test_classifier_schema():
    result, usage = run_classifier(QUESTION)
    assert result["type"] in ("factual", "opinion", "ambiguous")
    assert isinstance(result["interpretation"], str) and result["interpretation"]
    assert isinstance(result["reason"], str) and result["reason"]
    assert usage is None
```

- [ ] **Step 2: Run to verify it fails**

```bash
MOCK=1 python -m pytest tests/test_agents.py::test_classifier_schema -v
```
Expected: FAIL — `ImportError: cannot import name 'run_classifier'`

- [ ] **Step 3: Add classifier prompts to `app/prompts.py`**

```python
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
```

- [ ] **Step 4: Add classifier mock and agent function to `app/agents.py`**

Add to imports at top of prompts import line:
```python
from app.prompts import (
    SPECIALIST_SYSTEM, SPECIALIST_USER,
    SKEPTIC_SYSTEM, SKEPTIC_USER,
    MODERATOR_SYSTEM, MODERATOR_USER,
    CLASSIFIER_SYSTEM, CLASSIFIER_USER,
)
```

Add mock function:
```python
def _mock_classifier(question: str) -> tuple[dict, None]:
    return {
        "type": "opinion",
        "interpretation": f"[MOCK] Asking for a subjective judgment about '{question}'",
        "reason": "[MOCK] Question asks for a comparison or preference.",
    }, None
```

Add agent function:
```python
def run_classifier(question: str) -> tuple[dict, object]:
    if MOCK:
        return _mock_classifier(question)
    return _call(
        system=CLASSIFIER_SYSTEM,
        user=CLASSIFIER_USER.format(question=question),
        model=FAST_MODEL,
    )
```

- [ ] **Step 5: Run test to verify it passes**

```bash
MOCK=1 python -m pytest tests/test_agents.py::test_classifier_schema -v
```
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add app/prompts.py app/agents.py tests/test_agents.py
git commit -m "feat: add question classifier agent"
```

---

## Task 3: Add specialist rebuttal (prompts + agent + test)

**Files:**
- Modify: `app/prompts.py`
- Modify: `app/agents.py`
- Modify: `tests/test_agents.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/test_agents.py`:

```python
from app.agents import run_specialist_rebuttal  # add to imports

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
```

- [ ] **Step 2: Run to verify it fails**

```bash
MOCK=1 python -m pytest tests/test_agents.py::test_specialist_rebuttal_schema -v
```
Expected: FAIL — `ImportError: cannot import name 'run_specialist_rebuttal'`

- [ ] **Step 3: Add prompts to `app/prompts.py`**

```python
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
```

- [ ] **Step 4: Add mock and agent function to `app/agents.py`**

Add to imports:
```python
from app.prompts import (
    ...
    SPECIALIST_REBUTTAL_SYSTEM, SPECIALIST_REBUTTAL_USER,
)
```

Add mock:
```python
def _mock_specialist_rebuttal(question: str, specialist_answer: str,
                               skeptic_concerns: list) -> tuple[dict, None]:
    return {
        "role": "specialist_rebuttal",
        "rebuttal": "[MOCK] The first concern is valid and I refine my position accordingly. The remaining concerns miss the point of my original answer.",
        "position_update": "refined",
    }, None
```

Add agent function:
```python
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
```

- [ ] **Step 5: Run test to verify it passes**

```bash
MOCK=1 python -m pytest tests/test_agents.py::test_specialist_rebuttal_schema -v
```
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add app/prompts.py app/agents.py tests/test_agents.py
git commit -m "feat: add specialist rebuttal agent"
```

---

## Task 4: Add convergence judge (prompts + agent + test)

**Files:**
- Modify: `app/prompts.py`
- Modify: `app/agents.py`
- Modify: `tests/test_agents.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/test_agents.py`:

```python
from app.agents import run_convergence_judge  # add to imports

def test_convergence_judge_schema():
    result, usage = run_convergence_judge(
        specialist_answer="Remote work is better for focused tasks.",
        specialist_rebuttal="I refined my position: remote work is better for focused tasks, not all tasks.",
        position_update="refined",
        skeptic_concerns=["Ignores collaboration needs.", "No data cited."],
    )
    assert isinstance(result["converged"], bool)
    assert isinstance(result["reason"], str) and result["reason"]
    assert usage is None
```

- [ ] **Step 2: Run to verify it fails**

```bash
MOCK=1 python -m pytest tests/test_agents.py::test_convergence_judge_schema -v
```
Expected: FAIL — `ImportError: cannot import name 'run_convergence_judge'`

- [ ] **Step 3: Add prompts to `app/prompts.py`**

```python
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
```

- [ ] **Step 4: Add mock and agent function to `app/agents.py`**

Add to imports:
```python
from app.prompts import (
    ...
    JUDGE_SYSTEM, JUDGE_USER,
)
```

Add mock:
```python
def _mock_judge(specialist_answer: str, specialist_rebuttal: str,
                position_update: str, skeptic_concerns: list) -> tuple[dict, None]:
    return {
        "converged": True,
        "reason": "[MOCK] The specialist addressed the core concerns adequately.",
    }, None
```

Add agent function:
```python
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
```

- [ ] **Step 5: Run test to verify it passes**

```bash
MOCK=1 python -m pytest tests/test_agents.py::test_convergence_judge_schema -v
```
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add app/prompts.py app/agents.py tests/test_agents.py
git commit -m "feat: add convergence judge agent"
```

---

## Task 5: Add skeptic round 2 (prompts + agent + test)

**Files:**
- Modify: `app/prompts.py`
- Modify: `app/agents.py`
- Modify: `tests/test_agents.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/test_agents.py`:

```python
from app.agents import run_skeptic_round2  # add to imports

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
```

- [ ] **Step 2: Run to verify it fails**

```bash
MOCK=1 python -m pytest tests/test_agents.py::test_skeptic_round2_schema -v
```
Expected: FAIL — `ImportError: cannot import name 'run_skeptic_round2'`

- [ ] **Step 3: Add prompt to `app/prompts.py`**

Round 2 reuses `SKEPTIC_SYSTEM` but gets a different user prompt focused on the rebuttal:

```python
SKEPTIC_ROUND2_USER = """\
Question: {question}

Specialist's original answer:
{specialist_answer}

Specialist's rebuttal (position: {position_update}):
{specialist_rebuttal}

Your original concerns:
{original_concerns}

Which of your concerns did the rebuttal NOT adequately address? List only unresolved or new concerns introduced by the rebuttal.

Return JSON with this exact structure:
{{
  "role": "skeptic",
  "critique": "<one-sentence assessment of the rebuttal>",
  "concerns": ["<unresolved or new concern 1>", ...]
}}"""
```

- [ ] **Step 4: Add mock and agent function to `app/agents.py`**

Add to imports:
```python
from app.prompts import (
    ...
    SKEPTIC_ROUND2_USER,
)
```

Add mock:
```python
def _mock_skeptic_round2(question: str, specialist_answer: str, specialist_rebuttal: str,
                          position_update: str, original_concerns: list) -> tuple[dict, None]:
    return {
        "role": "skeptic",
        "critique": "[MOCK] The rebuttal addressed most concerns but one key issue remains unresolved.",
        "concerns": ["[MOCK] The concern about long-term effects was not addressed."],
    }, None
```

Add agent function:
```python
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
```

- [ ] **Step 5: Run test to verify it passes**

```bash
MOCK=1 python -m pytest tests/test_agents.py::test_skeptic_round2_schema -v
```
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add app/prompts.py app/agents.py tests/test_agents.py
git commit -m "feat: add skeptic round 2 agent"
```

---

## Task 6: Update moderator and specialist prompts; fix moderator test

**Files:**
- Modify: `app/prompts.py`
- Modify: `tests/test_agents.py`

The moderator now receives the full picture: original answer, rebuttal, position_update, converged status, and remaining concerns.

- [ ] **Step 1: Update `MODERATOR_USER` in `app/prompts.py`**

Replace the existing `MODERATOR_USER` with:

```python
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
```

- [ ] **Step 2: Update `SPECIALIST_USER` in `app/prompts.py`** to prompt explicit interpretation

Replace the existing `SPECIALIST_USER` with:

```python
SPECIALIST_USER = """\
Question type: {question_type}
Question: {question}

If you are uncertain about any term or premise in the question, state your interpretation explicitly before answering. Do not assert confident answers to questions where the premise is unclear.

Return JSON with this exact structure:
{{
  "role": "specialist",
  "answer": "<your answer, starting with your interpretation if uncertain>",
  "confidence": "high" | "medium" | "low"
}}"""
```

- [ ] **Step 3: Update `run_specialist` in `app/agents.py`** to accept and forward the new params

```python
def run_specialist(question: str, question_type: str = "unknown") -> tuple[dict, object]:
    if MOCK:
        return _mock_specialist(question)
    return _call(
        system=SPECIALIST_SYSTEM,
        user=SPECIALIST_USER.format(
            question=question,
            question_type=question_type,
        ),
        model=SMART_MODEL,
    )
```

- [ ] **Step 4: Update the moderator test in `tests/test_agents.py`**

Replace `test_moderator_schema` with:

```python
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
```

- [ ] **Step 5: Run all tests**

```bash
MOCK=1 python -m pytest tests/test_agents.py -v
```
Expected: 7 passed (3 original + 4 new).

- [ ] **Step 6: Commit**

```bash
git add app/prompts.py app/agents.py tests/test_agents.py
git commit -m "feat: update specialist and moderator prompts for V2 context"
```

---

## Task 7: Rewrite orchestrator with V2 branching flow

**Files:**
- Modify: `app/orchestrator.py`
- Modify: `tests/test_agents.py`

- [ ] **Step 1: Write the failing orchestrator test**

Add to `tests/test_agents.py`:

```python
def test_orchestrator_returns_full_result():
    from app.orchestrator import run_debate
    result, usages = run_debate("Is remote work better than office work?")
    assert result is not None
    assert result["question_type"] in ("factual", "opinion", "ambiguous")
    assert "specialist" in result
    assert "skeptic" in result
    assert "specialist_rebuttal" in result
    assert "converged" in result
    assert "moderator" in result

def test_orchestrator_convergence_skips_round2():
    from app.orchestrator import run_debate
    # Mock judge always returns converged=True, so round 2 must be None
    result, usages = run_debate("Is remote work better than office work?")
    assert result is not None
    assert result["converged"] is True
    assert result["skeptic_round2"] is None
```

- [ ] **Step 2: Run to verify tests fail**

```bash
MOCK=1 python -m pytest tests/test_agents.py::test_orchestrator_returns_full_result tests/test_agents.py::test_orchestrator_convergence_skips_round2 -v
```
Expected: FAIL — orchestrator does not yet return these keys.

- [ ] **Step 3: Rewrite `app/orchestrator.py`**

```python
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
          -> if diverged: Skeptic Round 2 -> Moderator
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
```

- [ ] **Step 4: Run all tests**

```bash
MOCK=1 python -m pytest tests/test_agents.py -v
```
Expected: 9 passed.

- [ ] **Step 5: Commit**

```bash
git add app/orchestrator.py tests/test_agents.py
git commit -m "feat: rewrite orchestrator with V2 branching flow and convergence check"
```

---

## Task 8: Update main.py (argparse, new display sections)

**Files:**
- Modify: `app/main.py`

- [ ] **Step 1: Rewrite `app/main.py`**

```python
import json
import argparse
from app.orchestrator import run_debate


def main():
    parser = argparse.ArgumentParser(description="Run a multi-agent debate.")
    parser.add_argument("--json", action="store_true", help="Print raw JSON at end.")
    args = parser.parse_args()

    print("=== Debate Engine ===")
    question = input("Enter your question: ").strip()

    if not question:
        print("No question entered. Exiting.")
        return

    result, usages = run_debate(question)

    if result is None:  # ambiguous question — orchestrator already printed the message
        return

    print("\n--- Specialist ---")
    print(result["specialist"].get("answer", ""))
    print(f"Confidence: {result['specialist'].get('confidence', 'unknown')}")

    print("\n--- Skeptic ---")
    print(result["skeptic"].get("critique", ""))
    for concern in result["skeptic"].get("concerns", []):
        print(f"  - {concern}")

    print("\n--- Specialist Rebuttal ---")
    print(result["specialist_rebuttal"].get("rebuttal", ""))
    print(f"Position: {result['specialist_rebuttal'].get('position_update', 'unknown')}")

    converged = result.get("converged", True)
    print(f"\n[{'Converged' if converged else 'Diverged'} — {result.get('convergence_reason', '')}]")

    if not converged and result.get("skeptic_round2"):
        print("\n--- Skeptic Round 2 ---")
        print(result["skeptic_round2"].get("critique", ""))
        for concern in result["skeptic_round2"].get("concerns", []):
            print(f"  - {concern}")

    print("\n--- Moderator (Final Answer) ---")
    print(result["moderator"].get("final_answer", ""))
    print(f"Reasoning: {result['moderator'].get('reasoning', '')}")

    if usages:
        total_in = sum(getattr(u, "input_tokens", 0) for u in usages)
        total_out = sum(getattr(u, "output_tokens", 0) for u in usages)
        print(f"\n[Tokens used: {total_in} in / {total_out} out]")

    if args.json:
        print("\n--- Raw JSON ---")
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run full test suite**

```bash
MOCK=1 python -m pytest tests/test_agents.py -v
```
Expected: 9 passed.

- [ ] **Step 3: Smoke test with mock mode end-to-end**

```bash
MOCK=1 python -m app.main
```
Enter: `Is remote work better than office work?`

Expected output (no JSON fences, clean sections):
```
[Classifying question...]
[Specialist]
[Skeptic]
[Specialist Rebuttal]
[Convergence Check]
[Moderator]

--- Specialist ---
...
--- Skeptic ---
...
--- Specialist Rebuttal ---
...
[Converged — ...]
--- Moderator (Final Answer) ---
...
[Tokens used: 0 in / 0 out]
```

- [ ] **Step 4: Smoke test --json flag**

```bash
MOCK=1 python -m app.main --json
```
Expected: same output plus `--- Raw JSON ---` section at the end.

- [ ] **Step 5: Commit**

```bash
git add app/main.py
git commit -m "feat: add argparse --json flag and V2 display sections to main"
```

---

## Self-Review

**Spec coverage check:**

| Spec requirement | Covered by task |
|-----------------|----------------|
| Classifier → ambiguous → stop | Task 7 (orchestrator), Task 8 (main exit) |
| Specialist uses SMART_MODEL | Task 1 |
| Skeptic uses FAST_MODEL | Task 1 |
| Specialist rebuttal agent | Task 3 |
| Convergence judge (separate call) | Task 4 |
| Skeptic round 2 (only if diverged) | Task 5, Task 7 |
| Moderator gets full context | Task 6 |
| No JSON fences in output | Task 1 (buffered _call) |
| `--json` flag | Task 8 |
| Token usage printed | Task 8 (preserved from V1) |
| Schema tests for all new agents | Tasks 2-5 |
| Orchestrator convergence test | Task 7 |
| Specialist explicitly states interpretation | Task 6 (SPECIALIST_USER update) |
| Moderator decisive not balanced | Task 6 (MODERATOR_USER) |

**Placeholder scan:** None found.

**Type consistency check:**
- `run_specialist(question, question_type)` — defined Task 6, used Task 7 ✓
- `run_specialist_rebuttal(question, specialist_answer, skeptic_concerns)` — defined Task 3, used Task 7 ✓
- `run_convergence_judge(specialist_answer, specialist_rebuttal, position_update, skeptic_concerns)` — defined Task 4, used Task 7 ✓
- `run_skeptic_round2(question, specialist_answer, specialist_rebuttal, position_update, original_concerns)` — defined Task 5, used Task 7 ✓
- `run_moderator(question, specialist_answer, specialist_rebuttal, position_update, specialist_confidence, skeptic_critique, skeptic_concerns, converged)` — defined Task 1, test updated Task 6, used Task 7 ✓
