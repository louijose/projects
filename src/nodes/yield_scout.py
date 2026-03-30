"""Data gathering node - fetches yields and portfolio balances."""

from langchain_core.messages import HumanMessage

from src.state import YieldFarmState
from src.tools.defi_tools import fetch_yield_opportunities
from src.tools.onchain_tools import get_portfolio_balances
from src.utils.formatting import format_portfolio, format_yields


def yield_scout(state: YieldFarmState) -> dict:
    """Gather all data the LLM needs: current portfolio + available yields.

    This node does NOT use the LLM. It's a pure data-gathering node.
    """
    config = state.get("config", {})
    target_chains = config.get("target_chains", [1, 42161, 8453, 10, 137])
    stablecoins_only = config.get("stablecoins_only", True)
    wallet_address = config.get("wallet_address", "")

    # Fetch yield opportunities from DeFiLlama
    yields_result = fetch_yield_opportunities.invoke({
        "target_chains": target_chains,
        "stablecoins_only": stablecoins_only,
    })
    opportunities = yields_result.get("opportunities", [])

    # Fetch portfolio balances
    portfolio_result = get_portfolio_balances.invoke({
        "wallet_address": wallet_address,
        "target_chains": target_chains,
        "rpcs": config.get("rpcs", {}),
    })

    # Build summary message for the LLM
    portfolio_summary = format_portfolio(portfolio_result)
    yields_summary = format_yields(opportunities)

    summary = (
        f"{portfolio_summary}\n\n"
        f"{yields_summary}\n\n"
        f"Scanned {yields_result.get('total_scanned', 0)} pools, "
        f"{yields_result.get('total_after_filter', 0)} matched filters, "
        f"showing top {yields_result.get('num_opportunities', 0)}."
    )

    return {
        "portfolio": portfolio_result,
        "yield_opportunities": opportunities,
        "messages": [HumanMessage(content=summary)],
    }
