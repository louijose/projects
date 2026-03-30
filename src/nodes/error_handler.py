"""Error handling node - handles failed transfers."""

from langchain_core.messages import HumanMessage

from src.state import YieldFarmState
from src.utils.logging import append_trade_log


def error_handler(state: YieldFarmState) -> dict:
    """Handle failed transfers gracefully with actionable next steps."""
    exec_status = state.get("execution_status", {})
    proposed = state.get("proposed_action", {})

    substatus = exec_status.get("lifi_substatus", "")
    tx_hash = exec_status.get("tx_hash", "N/A")
    poll_count = exec_status.get("poll_count", 0)

    if substatus == "REFUNDED":
        message = (
            f"TRANSFER REFUNDED:\n"
            f"  TX: {tx_hash}\n"
            f"  Funds were returned to your wallet. No loss incurred.\n"
            f"  This can happen due to slippage or bridge issues.\n"
            f"  Consider increasing slippage tolerance or trying a different route."
        )
    elif poll_count >= 40:
        message = (
            f"TRANSFER TIMEOUT:\n"
            f"  TX: {tx_hash}\n"
            f"  Status polling timed out after {poll_count} attempts (10 min).\n"
            f"  The transfer may still be processing.\n"
            f"  Check status manually: https://scan.li.fi/tx/{tx_hash}"
        )
    else:
        message = (
            f"TRANSFER FAILED:\n"
            f"  TX: {tx_hash}\n"
            f"  Status: {exec_status.get('lifi_status', 'UNKNOWN')}\n"
            f"  Substatus: {substatus or 'N/A'}\n"
            f"  Check transaction on block explorer for details.\n"
            f"  LI.FI scan: https://scan.li.fi/tx/{tx_hash}"
        )

    # Log the failed trade
    trade_record = {
        "tx_hash": tx_hash,
        "status": exec_status.get("lifi_status"),
        "substatus": substatus,
        "bridge": exec_status.get("bridge"),
        "from_chain": exec_status.get("from_chain"),
        "to_chain": exec_status.get("to_chain"),
        "action_type": proposed.get("action_type"),
        "error": True,
        "poll_count": poll_count,
        "started_at": exec_status.get("started_at"),
    }
    append_trade_log(trade_record)

    print(f"\n{message}")

    return {
        "messages": [HumanMessage(content=message)],
    }
