# Debate Engine

A minimal Python CLI app that runs a one-round multi-agent debate using Claude.

## How it works

1. You type a question.
2. A **specialist** answers it.
3. A **skeptic** critiques the answer.
4. A **moderator** writes the final balanced answer.

All internal communication is structured JSON.

## Setup

```bash
pip install anthropic
export COMPASS_API_KEY=your_dqp_key_here
```

## Run

```bash
COMPASS_API_KEY=your_dqp_key_here python -m app.main
```

To run without an API key (mock mode):

```bash
MOCK=1 python -m app.main
```

To use a different model:

```bash
DEBATE_MODEL=claude-sonnet-4-6 COMPASS_API_KEY=... python -m app.main
```

## Sample questions

See `tests/sample_questions.txt` for ideas.

## Files

| File | Purpose |
|------|---------|
| `app/main.py` | CLI entry point |
| `app/orchestrator.py` | Runs the debate flow |
| `app/agents.py` | Calls Claude for each role |
| `app/prompts.py` | Prompt templates |
