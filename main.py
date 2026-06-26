"""
Main Entry Point
----------------
Demonstrates the Plan → Execute → Aggregate pipeline with sample queries.

Usage:
  export GOOGLE_API_KEY=your_key_here
  python main.py

  # Or with a custom query:
  python main.py "Who are the top 3 customers by revenue in the West region?"
"""

import asyncio
import sys
import os

from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agents.pipeline import PlanExecuteAggregatePipeline


# ── Config ─────────────────────────────────────────────────────────────────────

MODEL = "gemini-2.0-flash"   # swap for gemini-1.5-pro etc.

SAMPLE_QUERIES = [
    "Who are the top 5 customers by total revenue?",
    "Show me the top 3 customers in the West region ranked by revenue.",
    "Which customers placed the most orders? Give me top 5.",
]


# ── Runner ─────────────────────────────────────────────────────────────────────

async def run_pipeline(query: str):
    """Run a single query through the full pipeline."""

    print(f"\n{'━'*60}")
    print(f"🧑 User Query: {query}")
    print(f"{'━'*60}")

    # Build pipeline
    pipeline = PlanExecuteAggregatePipeline.create(model=MODEL)

    # Session service (in-memory for demo; swap for VertexAI session service in prod)
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name="adk_planner",
        user_id="demo_user",
    )

    # Runner wires the pipeline to a session
    runner = Runner(
        agent=pipeline,
        session_service=session_service,
    )

    # Run and collect the final answer
    final_answer = None
    async for event in runner.run_async(
        user_id="demo_user",
        session_id=session.id,
        new_message=types.Content(
            role="user",
            parts=[types.Part(text=query)]
        ),
    ):
        if event.is_final_response() and event.content:
            for part in event.content.parts:
                if hasattr(part, "text") and part.text:
                    final_answer = part.text

    # Print the final answer
    print(f"\n{'━'*60}")
    print("📊 FINAL ANSWER:")
    print('━'*60)
    print(final_answer or "(no final answer produced)")
    print('━'*60)

    # Also show the plan that was produced
    plan = session_service._sessions.get(
        ("adk_planner", "demo_user", session.id)
    )
    if plan:
        stored_plan = plan.state.get("plan", {})
        if stored_plan and "rewritten_query" in stored_plan:
            print(f"\n🔍 Rewritten Query : {stored_plan['rewritten_query']}")
            print(f"💡 Planner Reasoning: {stored_plan.get('reasoning', '')}")


async def main():
    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else SAMPLE_QUERIES[0]
    await run_pipeline(query)


if __name__ == "__main__":
    # Validate API key
    if not os.environ.get("GOOGLE_API_KEY"):
        print("⚠️  GOOGLE_API_KEY not set.")
        print("   export GOOGLE_API_KEY=your_key_here")
        print("   Then run: python main.py")
        sys.exit(1)

    asyncio.run(main())
