"""
Dynamic Executor
----------------
This is the heart of Option B.

It reads the execution plan from session.state["plan"] (written by the Planner)
and dispatches sub-agents one by one in the order specified by the plan.

Before each sub-agent runs, the executor writes that step's "inputs" into
session.state — so the sub-agent can read them as if they were always there.

This gives us:
  - Runtime-dynamic dispatch (plan decided at runtime, not compile time)
  - Full auditability (plan is an explicit artifact in session.state)
  - Clean separation between "thinking" (Planner) and "doing" (Executor)
"""

from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event


class DynamicExecutorAgent(BaseAgent):
    """
    Reads session.state["plan"] and executes each step's agent in sequence.

    For each step:
      1. Write the step's "inputs" into session.state
      2. Look up the sub-agent by name from self._agent_map
      3. Run it (yielding all its events)
      4. The sub-agent writes its result to session.state via output_key
      5. Move to the next step
    """

    # Map of agent_name -> BaseAgent instance (populated at creation time)
    _agent_map: dict = {}

    class Config:
        arbitrary_types_allowed = True

    @classmethod
    def create(cls, sub_agents: dict) -> "DynamicExecutorAgent":
        """
        sub_agents: dict[str, BaseAgent] — the registry of available agents.
        """
        instance = cls(
            name="dynamic_executor",
            description="Executes the plan produced by the Query Planner.",
            sub_agents=list(sub_agents.values()),  # register with ADK for parenting
        )
        instance._agent_map = sub_agents
        return instance

    async def _run_async_impl(self, ctx: InvocationContext):
        plan = ctx.session.state.get("plan", {})

        if "error" in plan:
            print(f"\n❌ Executor skipped — planner error: {plan['error']}")
            return

        steps = plan.get("steps", [])
        if not steps:
            print("\n⚠️  Executor: no steps in plan.")
            return

        print(f"\n{'='*60}")
        print(f"⚙️  EXECUTOR — Running {len(steps)} steps")
        print('='*60)

        for i, step in enumerate(steps):
            agent_name = step["agent"]
            step_inputs = step.get("inputs", {})

            print(f"\n▶ Step {i+1}/{len(steps)}: {agent_name}")

            # Inject this step's inputs into session state
            for key, value in step_inputs.items():
                ctx.session.state[key] = value
                print(f"   set session.state['{key}'] = {repr(value)[:80]}")

            # Look up agent
            agent = self._agent_map.get(agent_name)
            if agent is None:
                print(f"   ❌ Unknown agent '{agent_name}' — skipping step")
                continue

            # Run the agent and stream its events
            async for event in agent.run_async(ctx):
                yield event

            # Show what was written to state
            from agents.registry import AGENT_REGISTRY
            if agent_name in AGENT_REGISTRY:
                out_key = AGENT_REGISTRY[agent_name].output_key
                result = ctx.session.state.get(out_key, "<not set>")
                preview = str(result)[:120] + ("..." if len(str(result)) > 120 else "")
                print(f"   ✅ {agent_name} wrote to session.state['{out_key}']: {preview}")

        print(f"\n{'='*60}")
        print("⚙️  EXECUTOR — All steps complete")
        print('='*60)
