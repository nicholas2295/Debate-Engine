# Project Goal

Build a small Python command-line app that runs a bounded multi-agent debate.

# Version 1 Rules (completed)

- ~~Stop after 1 debate round.~~ → upgraded in V2
- ~~Use 3 roles only: specialist, skeptic, moderator.~~ → expanded in V2
- Keep the project very small.
- Use Python only. Build a CLI app first, not a web app.
- Keep every file short and readable.
- Explain changes before making large edits.
- Prefer simple code over clever code.
- Save money and tokens by avoiding unnecessary loops.

# Version 2 Rules (current)

## Debate Flow
Classifier → Specialist → Skeptic → Specialist Rebuttal → Convergence Judge
  → if converged: Moderator (fast path)
  → if diverged: Skeptic Round 2 → Moderator (full path)

## Roles
- **Classifier**: Detects ambiguous questions before spending tokens. Ambiguous = stop and ask user to clarify.
- **Specialist**: Domain expert. Uses SMART_MODEL. Must flag uncertain interpretations explicitly.
- **Skeptic**: Finds substantive weaknesses in content, not just form. Uses FAST_MODEL.
- **Specialist Rebuttal**: Specialist responds to skeptic's concerns. Uses SMART_MODEL.
- **Convergence Judge**: Separate LLM call to detect if positions have converged. Uses FAST_MODEL.
- **Moderator**: Decisive, not balanced. Ranks and dismisses concerns. Uses SMART_MODEL.

## Model Strategy
- SMART_MODEL (default: claude-sonnet-4-6): Specialist, Specialist Rebuttal, Moderator
- FAST_MODEL (default: claude-haiku-4-5@20251001): Classifier, Skeptic, Judge, Skeptic Round 2
- Both configurable via env vars.

## Output Rules
- Every agent returns structured JSON.
- Raw JSON is hidden behind `--json` flag (not shown by default).
- The moderator must always produce a final, decisive answer.
- Token usage is always printed at the end.

## File Rules
- Keep files small and readable.
- Use descriptive names.
- Add comments that explain the code in plain English.