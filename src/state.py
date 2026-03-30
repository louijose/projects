from typing import Annotated, Optional, TypedDict

from langgraph.graph.message import add_messages


class YieldFarmState(TypedDict):
    """State schema for the yield farming agent graph."""

    # LangGraph message history for LLM reasoning
    messages: Annotated[list, add_messages]

    # Portfolio snapshot: positions, total_value_usd, timestamp
    portfolio: dict

    # Yield opportunities from DeFiLlama
    yield_opportunities: list

    # Proposed rebalancing action (set by strategy_engine)
    proposed_action: Optional[dict]

    # Execution tracking: tx_hash, lifi_status, poll_count, etc.
    execution_status: Optional[dict]

    # Agent configuration flags
    config: dict
