# Debate Engine V2 — Rebuttal Round Design

**Date:** 2026-05-11
**Status:** Approved, pending implementation

---

## Context

Version 1 produced a working debate but with a structural weakness: it was a sequential monologue (specialist states → skeptic critiques → moderator decides). The specialist never saw the skeptic's concerns, so confident hallucinations propagated straight to the final answer (demonstrated by the "vibe coding" test run where the specialist wrongly claimed the term didn't exist).

V2 adds a rebuttal round and a convergence check to create genuine back-and-forth, plus question preprocessing to stop ambiguous questions before spending tokens.

---

## Debate Flow

```
[Classifier]  ← FAST_MODEL
      │
 ambiguous? ──► print interpretations, exit (no debate)
      │
[Specialist]  ← SMART_MODEL
      │
[Skeptic]  ← FAST_MODEL
      │
[Specialist Rebuttal]  ← SMART_MODEL
      │
[Convergence Judge]  ← FAST_MODEL
      │
 converged? ──► [Moderator] ← SMART_MODEL  (fast path)
      │
[Skeptic Round 2]  ← FAST_MODEL
      │
[Moderator]  ← SMART_MODEL  (full path)
```

---

## Agent Schemas

### Classifier
```json
{
  "type": "factual | opinion | ambiguous",
  "interpretation": "what the question is asking, or 2-3 possible meanings if ambiguous",
  "reason": "why this classification"
}
```

### Specialist (unchanged schema, updated prompt)
```json
{
  "role": "specialist",
  "answer": "...",
  "confidence": "high | medium | low"
}
```
Prompt change: must state its interpretation of the question explicitly before answering.

### Skeptic (unchanged)
```json
{
  "role": "skeptic",
  "critique": "one-sentence overall critique",
  "concerns": ["concern 1", "concern 2", ...]
}
```

### Specialist Rebuttal (new)
```json
{
  "role": "specialist_rebuttal",
  "rebuttal": "direct response to the skeptic's concerns",
  "position_update": "unchanged | refined | revised"
}
```

### Convergence Judge (new)
```json
{
  "converged": true,
  "reason": "why convergence was detected or not"
}
```

### Skeptic Round 2 (new — same schema as Skeptic)
```json
{
  "role": "skeptic",
  "critique": "assessment of the rebuttal",
  "concerns": ["only concerns NOT adequately addressed by the rebuttal"]
}
```

### Moderator (updated prompt)
```json
{
  "role": "moderator",
  "final_answer": "decisive answer",
  "reasoning": "which concerns were accepted or dismissed and why"
}
```
Moderator receives: original answer, rebuttal, `position_update`, `converged`, and round 2 concerns (if ran).

---

## Model Strategy

| Role | Tier | Default model |
|------|------|---------------|
| Classifier | FAST | claude-haiku-4-5@20251001 |
| Specialist | SMART | claude-sonnet-4-6 |
| Skeptic | FAST | claude-haiku-4-5@20251001 |
| Specialist Rebuttal | SMART | claude-sonnet-4-6 |
| Convergence Judge | FAST | claude-haiku-4-5@20251001 |
| Skeptic Round 2 | FAST | claude-haiku-4-5@20251001 |
| Moderator | SMART | claude-sonnet-4-6 |

Both configurable: `SMART_MODEL=...` and `FAST_MODEL=...` env vars.

---

## Streaming & Display

- **No raw JSON printed during streaming.** Buffer each agent's response, parse, then print the formatted section.
- Each agent's section prints cleanly: header, content, key fields (confidence, position_update, converged).
- Token usage printed at the end of every run.
- `--json` flag (via `argparse`) prints raw JSON after the formatted output. Off by default.

---

## Files Changed

| File | Changes |
|------|---------|
| `app/prompts.py` | 4 new (system, user) pairs: classifier, specialist_rebuttal, judge, skeptic_round2. Update specialist prompt (explicit interpretation). Update moderator prompt (receives full context). |
| `app/agents.py` | `_call()` gains `model` param. 4 new agent functions. SMART_MODEL / FAST_MODEL constants. Remove streaming print (buffer instead). |
| `app/orchestrator.py` | Full V2 flow with convergence branching. Returns `(result_dict, usages)`. |
| `app/main.py` | `argparse` for `--json`. Display sections for rebuttal, convergence, round 2. |
| `tests/test_agents.py` | Schema tests for 4 new agents. One orchestrator-level convergence short-circuit test. |

---

## Error Handling

| Case | Behaviour |
|------|-----------|
| `type: ambiguous` from classifier | Print interpretations, exit cleanly |
| Bad JSON from any agent | `RuntimeError` with raw response shown |
| Missing `COMPASS_API_KEY` | Clean error: `Set COMPASS_API_KEY=...` |
| Missing `SMART_MODEL` / `FAST_MODEL` | Safe defaults, never fails |

---

## Verification

1. `MOCK=1 python -m pytest tests/` — all schema + convergence tests pass
2. `COMPASS_API_KEY=... python -m app.main` — "Is Python better than JS?" produces rebuttal + moderator with no JSON fences visible
3. `COMPASS_API_KEY=... python -m app.main` — "vibe coding" question is now answered correctly (Sonnet knows the term)
4. Ambiguous question (e.g. "what is better?") — stops before debate, prints interpretations
5. `python -m app.main --json` — raw JSON appended after formatted output
