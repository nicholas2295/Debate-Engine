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
