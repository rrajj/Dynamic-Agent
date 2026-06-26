"""
Query Planner Agent
-------------------
Receives the user's raw query, understands it in the context of:
  - All available agents (from the registry)
  - Table schemas

Then produces a structured JSON execution plan written to session.state["plan"].

The plan format:
{
  "rewritten_query": "...",
  "reasoning": "...",
  "steps": [
    {
      "agent": "sql_agent",
      "inputs": {
        "sql_query": "SELECT ..."
      }
    },
    {
      "agent": "filter_agent",
      "inputs": {
        "filter_conditions": "region = West"
      }
    },
    ...
  ]
}
"""

import json
from google.adk.agents import BaseAgent, LlmAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from google.genai import types

from agents.registry import build_registry_context


PLANNER_INSTRUCTION_TEMPLATE = """
You are a Query Planner for a multi-agent data pipeline.

Your job:
1. Understand the user's question
2. Rewrite it as a precise, unambiguous data query
3. Devise a step-by-step plan using only the agents listed below
4. Output ONLY a valid JSON object — no explanation, no markdown fences

{registry_context}

=== OUTPUT FORMAT ===

Return exactly this JSON structure:
{{
  "rewritten_query": "<clear restatement of what the user wants>",
  "reasoning": "<brief explanation of your plan>",
  "steps": [
    {{
      "agent": "<agent_name>",
      "inputs": {{
        "<input_key>": "<value>"
      }}
    }}
  ]
}}

Rules:
- Use only agents from the registry above
- Each step's "inputs" provides the VALUES to set in session.state before that agent runs
- Agents automatically read from and write to session.state via their defined keys
- Do NOT skip steps — always end with formatter_agent
- For top_n, use an integer (e.g. 5)
- For rank_by, use a valid column name (e.g. "revenue", "total_orders")
- Output ONLY the JSON. No preamble. No markdown.
"""


class QueryPlannerAgent(BaseAgent):
    """
    A custom BaseAgent that:
    1. Uses an inner LlmAgent to generate a JSON execution plan
    2. Parses and validates the plan
    3. Writes it to session.state["plan"]
    """

    # Pydantic needs these declared at class level
    inner_llm: LlmAgent

    class Config:
        arbitrary_types_allowed = True

    @classmethod
    def create(cls, model: str) -> "QueryPlannerAgent":
        registry_ctx = build_registry_context()
        instruction = PLANNER_INSTRUCTION_TEMPLATE.format(registry_context=registry_ctx)

        inner_llm = LlmAgent(
            name="query_planner_llm",
            model=model,
            instruction=instruction,
            output_key="raw_plan",   # writes LLM output to session.state["raw_plan"]
        )

        return cls(
            name="query_planner",
            description="Plans the execution steps for a user query.",
            sub_agents=[inner_llm],
            inner_llm=inner_llm,
        )

    async def _run_async_impl(self, ctx: InvocationContext):
        """
        1. Run inner LLM to get raw JSON plan
        2. Parse it and validate it
        3. Write validated plan to session.state["plan"]
        """
        # Step 1: run inner LLM agent
        async for event in self.inner_llm.run_async(ctx):
            yield event  # forward events (so streaming works)

        # Step 2: read raw plan from session state
        raw_plan_str = ctx.session.state.get("raw_plan", "")
        print(f"\n{'='*60}")
        print("📋 QUERY PLANNER — Raw LLM output:")
        print(raw_plan_str)
        print('='*60)

        # Step 3: parse and store
        try:
            # Strip markdown fences if LLM adds them despite instructions
            cleaned = raw_plan_str.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("```")[1]
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:]
            plan = json.loads(cleaned.strip())

            # Validate structure
            assert "steps" in plan, "Plan missing 'steps'"
            assert isinstance(plan["steps"], list), "'steps' must be a list"
            for i, step in enumerate(plan["steps"]):
                assert "agent" in step, f"Step {i} missing 'agent'"
                assert "inputs" in step, f"Step {i} missing 'inputs'"

            ctx.session.state["plan"] = plan
            print(f"\n✅ Plan validated — {len(plan['steps'])} steps:")
            for i, step in enumerate(plan["steps"]):
                print(f"   {i+1}. {step['agent']} | inputs: {step['inputs']}")
            print()

        except (json.JSONDecodeError, AssertionError) as e:
            error_msg = f"Plan parsing failed: {e}\nRaw output:\n{raw_plan_str}"
            print(f"\n❌ {error_msg}")
            ctx.session.state["plan"] = {"steps": [], "error": error_msg}
