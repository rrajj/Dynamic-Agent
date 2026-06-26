"""
Agent Registry
--------------
Central catalog of all available sub-agents.
The Query Planner reads this to understand what agents exist,
what they accept as input, and what they produce as output.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentSpec:
    """Describes a sub-agent: its name, purpose, inputs, and outputs."""
    name: str
    description: str
    input_keys: list[str]          # keys it reads from session.state
    output_key: str                # key it writes to session.state
    example_use: str               # natural-language usage hint for the planner


# ── Table schemas (also injected into the Planner's context) ──────────────────

TABLE_SCHEMAS = {
    "orders": {
        "columns": ["order_id", "customer_id", "product_id", "quantity", "amount", "status", "created_at"],
        "description": "All customer purchase orders",
    },
    "customers": {
        "columns": ["customer_id", "name", "email", "region", "signup_date"],
        "description": "Customer master data",
    },
    "products": {
        "columns": ["product_id", "name", "category", "price", "stock"],
        "description": "Product catalog with pricing and inventory",
    },
    "returns": {
        "columns": ["return_id", "order_id", "reason", "refund_amount", "returned_at"],
        "description": "Product return and refund records",
    },
}


# ── Agent specs ────────────────────────────────────────────────────────────────

AGENT_REGISTRY: dict[str, AgentSpec] = {
    "sql_agent": AgentSpec(
        name="sql_agent",
        description="Executes SQL queries against the database and returns raw tabular results.",
        input_keys=["sql_query"],
        output_key="sql_result",
        example_use="Use when you need raw data from orders, customers, products, or returns tables.",
    ),
    "filter_agent": AgentSpec(
        name="filter_agent",
        description="Filters and sorts tabular data based on conditions (e.g. region, date range, category).",
        input_keys=["sql_result", "filter_conditions"],
        output_key="filtered_result",
        example_use="Use after sql_agent when you need to narrow results by a specific condition.",
    ),
    "aggregation_agent": AgentSpec(
        name="aggregation_agent",
        description="Computes aggregates: SUM, AVG, COUNT, MAX, MIN, GROUP BY on tabular data.",
        input_keys=["filtered_result"],
        output_key="aggregated_result",
        example_use="Use when the user wants totals, averages, or grouped summaries.",
    ),
    "ranking_agent": AgentSpec(
        name="ranking_agent",
        description="Ranks records by a numeric field. Returns top-N or bottom-N results.",
        input_keys=["aggregated_result", "rank_by", "top_n"],
        output_key="ranked_result",
        example_use="Use when the user asks for 'top 5', 'highest', 'lowest', or 'best'.",
    ),
    "formatter_agent": AgentSpec(
        name="formatter_agent",
        description="Formats raw data into a human-readable markdown table or bullet list.",
        input_keys=["ranked_result"],
        output_key="formatted_result",
        example_use="Use as the final step before aggregation to present data cleanly.",
    ),
}


def build_registry_context() -> str:
    """Serializes the registry and table schemas into a string for the Planner's system prompt."""
    lines = ["=== AVAILABLE AGENTS ===\n"]
    for spec in AGENT_REGISTRY.values():
        lines.append(f"Agent: {spec.name}")
        lines.append(f"  Description : {spec.description}")
        lines.append(f"  Reads from  : {spec.input_keys}")
        lines.append(f"  Writes to   : {spec.output_key}")
        lines.append(f"  When to use : {spec.example_use}")
        lines.append("")

    lines.append("=== DATABASE TABLE SCHEMAS ===\n")
    for table, schema in TABLE_SCHEMAS.items():
        cols = ", ".join(schema["columns"])
        lines.append(f"Table: {table}")
        lines.append(f"  Description : {schema['description']}")
        lines.append(f"  Columns     : {cols}")
        lines.append("")

    return "\n".join(lines)
