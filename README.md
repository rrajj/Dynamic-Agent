# ADK Plan → Execute → Aggregate Pipeline

A working implementation of **Option B** multi-agent architecture using
Google ADK 2.x — with a **separate Query Planner, Dynamic Executor, and Answer Aggregator**.

---

## Architecture

```
User Query
    │
    ▼
┌─────────────────────────────────┐
│  QueryPlannerAgent              │  Stage 1
│  • Knows all agents + schemas   │
│  • Rewrites the user query      │
│  • Produces JSON execution plan │
│  • Writes plan → session.state  │
└──────────────┬──────────────────┘
               │  session.state["plan"] = { steps: [...] }
               ▼
┌─────────────────────────────────┐
│  DynamicExecutorAgent           │  Stage 2
│  • Reads plan from session.state│
│  • Dispatches agents in order   │
│  • Injects each step's inputs   │
│  • Agents write results to state│
└──────────────┬──────────────────┘
               │  session.state["formatted_result"] = "| ..."
               ▼
┌─────────────────────────────────┐
│  AnswerAggregatorAgent          │  Stage 3
│  • Reads plan + all results     │
│  • Synthesizes natural language │
│  • Returns final answer to user │
└─────────────────────────────────┘
```

### Sub-Agents (Data Workers)

| Agent              | Reads from state         | Writes to state      |
|--------------------|--------------------------|----------------------|
| `sql_agent`        | `sql_query`              | `sql_result`         |
| `filter_agent`     | `sql_result`, `filter_conditions` | `filtered_result` |
| `aggregation_agent`| `filtered_result`        | `aggregated_result`  |
| `ranking_agent`    | `aggregated_result`, `rank_by`, `top_n` | `ranked_result` |
| `formatter_agent`  | `ranked_result`          | `formatted_result`   |

---

## Project Structure

```
adk_planner/
├── main.py                   # Entry point
├── requirements.txt
└── agents/
    ├── registry.py           # Agent catalog + table schemas
    ├── sub_agents.py         # SQL, filter, aggregation, ranking, formatter agents
    ├── planner.py            # QueryPlannerAgent (Stage 1)
    ├── executor.py           # DynamicExecutorAgent (Stage 2)
    ├── aggregator.py         # AnswerAggregatorAgent (Stage 3)
    └── pipeline.py           # Wires all three stages
```

---

## Setup & Run

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set your Gemini API key
export GOOGLE_API_KEY=your_key_here

# 3. Run with a default query
python main.py

# 4. Run with a custom query
python main.py "Who are the top 3 customers by revenue in the West region?"
```

---

## How It Works

### Stage 1 — Query Planner
The `QueryPlannerAgent` uses an inner `LlmAgent` with a system prompt that contains:
- The full agent registry (names, descriptions, input/output keys)
- All table schemas

The LLM produces a JSON execution plan like:
```json
{
  "rewritten_query": "Top 3 customers in West by revenue",
  "reasoning": "Need to query customers/orders, filter by West, aggregate, rank top 3",
  "steps": [
    { "agent": "sql_agent",          "inputs": { "sql_query": "SELECT ..." } },
    { "agent": "filter_agent",       "inputs": { "filter_conditions": "region = West" } },
    { "agent": "aggregation_agent",  "inputs": {} },
    { "agent": "ranking_agent",      "inputs": { "rank_by": "revenue", "top_n": 3 } },
    { "agent": "formatter_agent",    "inputs": {} }
  ]
}
```

### Stage 2 — Dynamic Executor
The `DynamicExecutorAgent` is a custom `BaseAgent` that:
1. Reads `session.state["plan"]`
2. Loops over each step
3. Injects that step's `inputs` into `session.state`
4. Looks up and runs the named sub-agent via `agent.run_async(ctx)`
5. Each sub-agent writes its output back to `session.state`

This is the key difference from Option A — the plan is an **explicit inspectable artifact**, and execution is **fully deterministic** given the plan.

### Stage 3 — Answer Aggregator
A final `LlmAgent` that reads the plan and all results from `session.state` and produces a polished natural-language answer.

---

## Extending This

**Add a new sub-agent:**
1. Implement the tool function in `sub_agents.py`
2. Add an `LlmAgent` with `output_key` set
3. Register it in `registry.py` with an `AgentSpec`
4. The Planner will automatically learn about it from the registry

**Add parallel execution:**
In `executor.py`, detect when consecutive steps have no data dependency and run them with `asyncio.gather()` instead of sequentially.

**Add real database:**
Replace mock functions in `sub_agents.py` with actual DB calls (SQLAlchemy, BigQuery, etc.)

**Production deployment:**
Swap `InMemorySessionService` for `VertexAiSessionService` and deploy via `adk deploy`.
