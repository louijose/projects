"""Route planning node - gets LI.FI routes and enriches the proposed action."""

from langchain_core.messages import HumanMessage

from src.state import YieldFarmState
from src.tools.lifi_tools import get_lifi_quote, get_lifi_routes
from src.registry.chains import CHAIN_NAMES
from src.utils.formatting import format_proposal


def route_planner(state: YieldFarmState) -> dict:
    """Take the proposed action and get the best LI.FI route with full tx data."""
    proposed = state.get("proposed_action")
    config = state.get("config", {})

    if not proposed or proposed.get("action_type") == "no_action":
        return {
            "messages": [HumanMessage(content="No action to plan routes for.")],
        }

    wallet = config.get("wallet_address", "")
    slippage = config.get("max_slippage", 0.005)

    from_chain = proposed["from_chain"]
    to_chain = proposed["to_chain"]
    from_token = proposed["from_token"]
    to_token = proposed["to_token"]
    amount = proposed["amount_raw"]

    # Get multiple routes for comparison
    routes_result = get_lifi_routes.invoke({
        "from_chain": from_chain,
        "to_chain": to_chain,
        "from_token": from_token,
        "to_token": to_token,
        "from_amount": amount,
        "from_address": wallet,
        "slippage": slippage,
    })

    # Get the best single quote with full tx data
    quote_result = get_lifi_quote.invoke({
        "from_chain": from_chain,
        "to_chain": to_chain,
        "from_token": from_token,
        "to_token": to_token,
        "from_amount": amount,
        "from_address": wallet,
        "slippage": slippage,
    })

    # Enrich the proposed action with route/quote data
    enriched = {**proposed}
    enriched["lifi_quote"] = quote_result
    enriched["lifi_routes"] = routes_result.get("routes", [])
    enriched["selected_route_index"] = 0

    if not quote_result.get("error"):
        enriched["estimated_gas_usd"] = quote_result.get("gas_costs_usd", 0)

    # Build approval summary
    from_chain_name = CHAIN_NAMES.get(from_chain, f"chain-{from_chain}")
    to_chain_name = CHAIN_NAMES.get(to_chain, f"chain-{to_chain}")

    num_routes = routes_result.get("num_routes", 0)
    route_info = f"Routes compared: {num_routes}"
    if num_routes > 1:
        routes = routes_result.get("routes", [])
        gas_costs = [r.get("gas_cost_usd", 0) for r in routes]
        if gas_costs:
            route_info += f" | Gas range: ${min(gas_costs):.2f} - ${max(gas_costs):.2f}"

    tool_used = quote_result.get("tool_used", "unknown") if not quote_result.get("error") else "N/A"
    est_output = quote_result.get("to_amount", "N/A") if not quote_result.get("error") else "N/A"

    summary = (
        f"PROPOSED TRADE:\n"
        f"  Action: {proposed.get('action_type', 'unknown')}\n"
        f"  From: {proposed.get('amount_human', '?')} on {from_chain_name}\n"
        f"  To: vault on {to_chain_name}\n"
        f"  Expected APY: {proposed.get('estimated_new_apy', 0):.2f}%\n"
        f"  Gas cost: ${enriched.get('estimated_gas_usd', 0):.2f}\n"
        f"  Route: {tool_used}\n"
        f"  Estimated output: {est_output}\n"
        f"  {route_info}\n"
        f"  Reason: {proposed.get('reason', 'N/A')}"
    )

    return {
        "proposed_action": enriched,
        "messages": [HumanMessage(content=summary)],
    }
