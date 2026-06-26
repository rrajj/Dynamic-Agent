"""
Sub-Agents
----------
Each sub-agent is a simple LlmAgent that:
  1. Reads its required keys from session.state
  2. Does its specific job
  3. Writes its result to session.state via output_key

In a real system these would call actual databases, APIs, etc.
Here they use mock logic so the pipeline is fully runnable without credentials.
"""

import json
from google.adk.agents import LlmAgent

# ── Mock tool functions (simulating real data operations) ─────────────────────

def run_sql_query(query: str) -> str:
    """
    Simulates executing a SQL query. In production, replace with
    a real DB connection (e.g. SQLAlchemy, BigQuery client, etc.)
    """
    print(f"\n  [sql_agent] Executing: {query}")
    # Return mock tabular data as JSON
    mock_data = [
        {"customer_id": "C001", "name": "Alice",   "region": "West",  "total_orders": 42, "revenue": 8400},
        {"customer_id": "C002", "name": "Bob",     "region": "East",  "total_orders": 31, "revenue": 6200},
        {"customer_id": "C003", "name": "Carol",   "region": "West",  "total_orders": 55, "revenue": 11000},
        {"customer_id": "C004", "name": "David",   "region": "North", "total_orders": 18, "revenue": 3600},
        {"customer_id": "C005", "name": "Eve",     "region": "East",  "total_orders": 67, "revenue": 13400},
        {"customer_id": "C006", "name": "Frank",   "region": "South", "total_orders": 23, "revenue": 4600},
        {"customer_id": "C007", "name": "Grace",   "region": "North", "total_orders": 39, "revenue": 7800},
        {"customer_id": "C008", "name": "Henry",   "region": "West",  "total_orders": 51, "revenue": 10200},
    ]
    return json.dumps(mock_data)


def apply_filter(data_json: str, conditions: str) -> str:
    """Filters rows from JSON data based on a condition string."""
    print(f"\n  [filter_agent] Applying filter: {conditions}")
    data = json.loads(data_json)
    # Simple mock: filter by region if mentioned
    conditions_lower = conditions.lower()
    if "west" in conditions_lower:
        data = [r for r in data if r.get("region") == "West"]
    elif "east" in conditions_lower:
        data = [r for r in data if r.get("region") == "East"]
    elif "north" in conditions_lower:
        data = [r for r in data if r.get("region") == "North"]
    elif "south" in conditions_lower:
        data = [r for r in data if r.get("region") == "South"]
    return json.dumps(data)


def compute_aggregation(data_json: str) -> str:
    """Sums revenue and counts orders per customer."""
    print(f"\n  [aggregation_agent] Computing aggregations...")
    data = json.loads(data_json)
    # Already aggregated in mock — just return with a computed 'avg_order_value'
    for row in data:
        if row.get("total_orders", 0) > 0:
            row["avg_order_value"] = round(row["revenue"] / row["total_orders"], 2)
        else:
            row["avg_order_value"] = 0
    return json.dumps(data)


def rank_results(data_json: str, rank_by: str = "revenue", top_n: int = 5) -> str:
    """Ranks data by a field and returns the top N rows."""
    print(f"\n  [ranking_agent] Ranking by '{rank_by}', top {top_n}")
    data = json.loads(data_json)
    sorted_data = sorted(data, key=lambda x: x.get(rank_by, 0), reverse=True)
    return json.dumps(sorted_data[:top_n])


def format_as_table(data_json: str) -> str:
    """Converts JSON rows into a markdown table string."""
    print(f"\n  [formatter_agent] Formatting results as markdown table...")
    data = json.loads(data_json)
    if not data:
        return "No results found."
    headers = list(data[0].keys())
    header_row = "| " + " | ".join(str(h).replace("_", " ").title() for h in headers) + " |"
    separator  = "| " + " | ".join("---" for _ in headers) + " |"
    rows = []
    for row in data:
        rows.append("| " + " | ".join(str(row.get(h, "")) for h in headers) + " |")
    return "\n".join([header_row, separator] + rows)


# ── Sub-agent definitions ──────────────────────────────────────────────────────

def create_sub_agents(model: str) -> dict:
    """
    Instantiates all sub-agents and returns them keyed by name.
    Each agent is given its tools and a focused instruction.
    """

    sql_agent = LlmAgent(
        name="sql_agent",
        model=model,
        description="Executes SQL queries and stores raw tabular results.",
        instruction="""
You are a SQL execution agent.

Read the SQL query from session state key 'sql_query'.
Call the run_sql_query tool with that query.
Store the result — do not modify, summarize, or explain it.
""",
        tools=[run_sql_query],
        output_key="sql_result",
    )

    filter_agent = LlmAgent(
        name="filter_agent",
        model=model,
        description="Filters tabular data from sql_result based on filter_conditions.",
        instruction="""
You are a data filter agent.

Read 'sql_result' and 'filter_conditions' from session state.
Call apply_filter(data_json=<sql_result>, conditions=<filter_conditions>).
Store the filtered output — do not modify it further.
""",
        tools=[apply_filter],
        output_key="filtered_result",
    )

    aggregation_agent = LlmAgent(
        name="aggregation_agent",
        model=model,
        description="Computes aggregations on filtered_result.",
        instruction="""
You are a data aggregation agent.

Read 'filtered_result' from session state.
Call compute_aggregation(data_json=<filtered_result>).
Store the aggregated output — do not explain it.
""",
        tools=[compute_aggregation],
        output_key="aggregated_result",
    )

    ranking_agent = LlmAgent(
        name="ranking_agent",
        model=model,
        description="Ranks aggregated_result by a field and returns top N.",
        instruction="""
You are a data ranking agent.

Read 'aggregated_result', 'rank_by', and 'top_n' from session state.
Call rank_results(data_json=<aggregated_result>, rank_by=<rank_by>, top_n=<top_n>).
Store the ranked output — do not explain it.
""",
        tools=[rank_results],
        output_key="ranked_result",
    )

    formatter_agent = LlmAgent(
        name="formatter_agent",
        model=model,
        description="Formats ranked_result into a human-readable markdown table.",
        instruction="""
You are a data formatting agent.

Read 'ranked_result' from session state.
Call format_as_table(data_json=<ranked_result>).
Store the formatted markdown output.
""",
        tools=[format_as_table],
        output_key="formatted_result",
    )

    return {
        "sql_agent":         sql_agent,
        "filter_agent":      filter_agent,
        "aggregation_agent": aggregation_agent,
        "ranking_agent":     ranking_agent,
        "formatter_agent":   formatter_agent,
    }
