"""
Answer Aggregator Agent
-----------------------
The final stage of the pipeline.

Reads the execution plan and all intermediate results from session.state,
then synthesizes a clear, natural-language final answer for the user.

It has access to:
  - session.state["plan"]            — the rewritten query and reasoning
  - session.state["formatted_result"] — the formatted data table
  - session.state["aggregated_result"] / ["ranked_result"] — raw data if needed
"""

from google.adk.agents import LlmAgent


AGGREGATOR_INSTRUCTION = """
You are the Answer Aggregator — the final stage of a multi-agent data pipeline.

Your job:
1. Read the rewritten query and reasoning from the plan in session state
2. Read the formatted data result from session state
3. Synthesize a clear, helpful, natural-language answer for the user

Session state you have access to:
- {plan}         — contains "rewritten_query" and "reasoning"
- {formatted_result} — the formatted data table from the pipeline
- {ranked_result}    — raw ranked data (use if formatted_result is missing)

Guidelines:
- Lead with a direct answer to the user's question
- Present the data table clearly
- Add 1-2 sentences of insight based on the data
- Be concise and business-focused
- Do NOT explain the pipeline or mention agents
"""


def create_aggregator_agent(model: str) -> LlmAgent:
    return LlmAgent(
        name="answer_aggregator",
        model=model,
        description="Synthesizes a final answer from all pipeline results.",
        instruction=AGGREGATOR_INSTRUCTION,
        output_key="final_answer",
    )
