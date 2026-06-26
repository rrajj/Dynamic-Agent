"""
Pipeline
--------
Wires the three stages together:

  QueryPlannerAgent  →  DynamicExecutorAgent  →  AnswerAggregatorAgent

Uses ADK's SequentialAgent (here implemented manually via BaseAgent to avoid
the deprecation warning) to run the three stages in order.

The shared session.state acts as the communication bus between stages.
"""

from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event

from agents.planner import QueryPlannerAgent
from agents.executor import DynamicExecutorAgent
from agents.aggregator import create_aggregator_agent
from agents.sub_agents import create_sub_agents


class PlanExecuteAggregatePipeline(BaseAgent):
    """
    Root pipeline agent that runs three stages sequentially:
      1. Query Planner   — understands query, produces plan
      2. Dynamic Executor — executes plan step by step
      3. Answer Aggregator — synthesizes final answer
    """

    class Config:
        arbitrary_types_allowed = True

    @classmethod
    def create(cls, model: str) -> "PlanExecuteAggregatePipeline":
        # Build sub-agents (the data workers)
        sub_agents = create_sub_agents(model)

        # Build the three pipeline stages
        planner  = QueryPlannerAgent.create(model)
        executor = DynamicExecutorAgent.create(sub_agents)
        aggregator = create_aggregator_agent(model)

        instance = cls(
            name="plan_execute_aggregate",
            description="Full pipeline: plan → execute → aggregate.",
            sub_agents=[planner, executor, aggregator],
        )
        instance._planner    = planner
        instance._executor   = executor
        instance._aggregator = aggregator
        return instance

    async def _run_async_impl(self, ctx: InvocationContext):
        """Run planner → executor → aggregator in sequence."""

        print("\n" + "🔷" * 30)
        print("PIPELINE START")
        print("🔷" * 30)

        # Stage 1: Planner
        print("\n📋 Stage 1: Query Planner")
        async for event in self._planner.run_async(ctx):
            yield event

        # Stage 2: Executor
        print("\n⚙️  Stage 2: Dynamic Executor")
        async for event in self._executor.run_async(ctx):
            yield event

        # Stage 3: Aggregator
        print("\n📊 Stage 3: Answer Aggregator")
        async for event in self._aggregator.run_async(ctx):
            yield event

        print("\n" + "🔷" * 30)
        print("PIPELINE COMPLETE")
        print("🔷" * 30)
