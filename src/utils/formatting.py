"""Pretty-print helpers for CLI output."""

from src.registry.chains import CHAIN_NAMES


def format_portfolio(portfolio: dict) -> str:
    """Format portfolio data for display."""
    positions = portfolio.get("positions", [])
    if not positions:
        return "No positions found (wallet may be empty)."

    lines = ["Current Portfolio:"]
    lines.append(f"  Total positions: {len(positions)}")
    lines.append("")

    for pos in positions:
        vault_tag = f" [{pos['vault_protocol']}]" if pos.get("vault_protocol") else ""
        apy_tag = f" (APY: {pos['current_apy']:.1f}%)" if pos.get("current_apy") else ""
        lines.append(
            f"  {pos['token_symbol']}{vault_tag} on {pos['chain_name']}: "
            f"{pos['balance_human']}{apy_tag}"
        )

    return "\n".join(lines)


def format_yields(opportunities: list) -> str:
    """Format yield opportunities for display."""
    if not opportunities:
        return "No yield opportunities found."

    lines = ["Top Yield Opportunities:"]
    for i, opp in enumerate(opportunities[:10], 1):
        lines.append(
            f"  {i}. {opp['project']} {opp['symbol']} on {opp['chain']} - "
            f"APY: {opp['apy']:.2f}% (base: {opp.get('apy_base', 0):.2f}% + "
            f"reward: {opp.get('apy_reward', 0):.2f}%) "
            f"TVL: ${opp['tvl_usd']:,.0f}"
        )

    return "\n".join(lines)


def format_proposal(proposed_action: dict) -> str:
    """Format a proposed trade for human review."""
    if not proposed_action:
        return "No action proposed."

    if proposed_action.get("action_type") == "no_action":
        return f"No action needed: {proposed_action.get('reason', 'N/A')}"

    from_chain = CHAIN_NAMES.get(proposed_action.get("from_chain", 0), "Unknown")
    to_chain = CHAIN_NAMES.get(proposed_action.get("to_chain", 0), "Unknown")

    lines = [
        "=" * 60,
        "PROPOSED TRADE",
        "=" * 60,
        f"  Action: {proposed_action.get('action_type', 'unknown')}",
        f"  Reason: {proposed_action.get('reason', 'N/A')}",
        f"  From: {proposed_action.get('amount_human', '?')} on {from_chain}",
        f"  To: vault on {to_chain}",
        f"  Expected APY: {proposed_action.get('estimated_new_apy', 0):.2f}%",
        f"  Gas cost: ${proposed_action.get('estimated_gas_usd', 0):.2f}",
        "=" * 60,
    ]

    return "\n".join(lines)


def format_execution_result(execution_status: dict) -> str:
    """Format execution result for display."""
    if not execution_status:
        return "No execution data."

    lines = [
        "TRADE RESULT:",
        f"  TX Hash: {execution_status.get('tx_hash', 'N/A')}",
        f"  Status: {execution_status.get('lifi_status', 'UNKNOWN')}",
        f"  Bridge: {execution_status.get('bridge', 'N/A')}",
    ]

    substatus = execution_status.get("lifi_substatus")
    if substatus:
        lines.append(f"  Substatus: {substatus}")

    return "\n".join(lines)
