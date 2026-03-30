"""Main LangGraph agent definition and compilation."""

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver

from src.state import YieldFarmState
from src.config import load_config
from src.nodes.yield_scout import yield_scout
from src.nodes.strategy_engine import strategy_engine
from src.nodes.route_planner import route_planner
from src.nodes.approval_gate import approval_gate
from src.nodes.executor import executor
from src.nodes.status_monitor import status_monitor
from src.nodes.log_result import log_result
from src.nodes.error_handler import error_handler


def should_rebalance(state: YieldFarmState) -> str:
    """Route after strategy_engine: go to route_planner or END."""
    action = state.get("proposed_action")
    if action and action.get("action_type") != "no_action":
        return "route_planner"
    return END


def check_completion(state: YieldFarmState) -> str:
    """Route after status_monitor: poll again, log_result, or error_handler."""
    status = state.get("execution_status", {})
    lifi_status = status.get("lifi_status", "PENDING")
    poll_count = status.get("poll_count", 0)

    if lifi_status == "DONE":
        return "log_result"
    elif lifi_status == "FAILED":
        return "error_handler"
    elif poll_count >= 40:  # 10 min timeout
        return "error_handler"
    else:
        return "status_monitor"  # Loop back, poll again


def build_graph() -> StateGraph:
    """Build the yield farming agent graph (uncompiled)."""
    graph = StateGraph(YieldFarmState)

    # Add all nodes
    graph.add_node("yield_scout", yield_scout)
    graph.add_node("strategy_engine", strategy_engine)
    graph.add_node("route_planner", route_planner)
    graph.add_node("approval_gate", approval_gate)
    graph.add_node("executor", executor)
    graph.add_node("status_monitor", status_monitor)
    graph.add_node("log_result", log_result)
    graph.add_node("error_handler", error_handler)

    # Edges
    graph.add_edge(START, "yield_scout")
    graph.add_edge("yield_scout", "strategy_engine")
    graph.add_conditional_edges("strategy_engine", should_rebalance)
    graph.add_edge("route_planner", "approval_gate")
    graph.add_edge("approval_gate", "executor")
    graph.add_edge("executor", "status_monitor")
    graph.add_conditional_edges("status_monitor", check_completion)
    graph.add_edge("log_result", END)
    graph.add_edge("error_handler", END)

    return graph


def create_app(
    db_path: str = "yield_agent.db",
    require_approval: bool = False,
):
    """Compile the graph with checkpointer and optional interrupt.

    Args:
        db_path: Path to SQLite database for state persistence
        require_approval: If True, interrupt before approval_gate for human review
    """
    graph = build_graph()
    checkpointer = SqliteSaver.from_conn_string(db_path)

    interrupt_before = ["approval_gate"] if require_approval else None

    return graph.compile(
        checkpointer=checkpointer,
        interrupt_before=interrupt_before,
    )


def initial_state(config_overrides: dict = None) -> YieldFarmState:
    """Build the initial state for a graph run."""
    config = load_config()
    if config_overrides:
        config.update(config_overrides)

    return {
        "messages": [],
        "portfolio": {},
        "yield_opportunities": [],
        "proposed_action": None,
        "execution_status": None,
        "config": config,
    }
