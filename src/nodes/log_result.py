"""Success logging node - records completed trades."""

from langchain_core.messages import HumanMessage

from src.state import YieldFarmState
from src.utils.logging import append_trade_log


def log_result(state: YieldFarmState) -> dict:
    """Log a completed trade for record-keeping."""
    exec_status = state.get("execution_status", {})
    proposed = state.get("proposed_action", {})

    trade_record = {
        "tx_hash": exec_status.get("tx_hash"),
        "status": exec_status.get("lifi_status"),
        "substatus": exec_status.get("lifi_substatus"),
        "bridge": exec_status.get("bridge"),
        "from_chain": exec_status.get("from_chain"),
        "to_chain": exec_status.get("to_chain"),
        "action_type": proposed.get("action_type"),
        "reason": proposed.get("reason"),
        "amount_human": proposed.get("amount_human"),
        "estimated_new_apy": proposed.get("estimated_new_apy"),
        "estimated_gas_usd": proposed.get("estimated_gas_usd"),
        "started_at": exec_status.get("started_at"),
        "poll_count": exec_status.get("poll_count"),
    }

    append_trade_log(trade_record)

    is_dry_run = exec_status.get("lifi_substatus") == "DRY_RUN"
    prefix = "[DRY RUN] " if is_dry_run else ""

    summary = (
        f"{prefix}TRADE COMPLETED:\n"
        f"  TX: {exec_status.get('tx_hash', 'N/A')}\n"
        f"  Status: {exec_status.get('lifi_status')} / {exec_status.get('lifi_substatus')}\n"
        f"  Bridge: {exec_status.get('bridge', 'N/A')}\n"
        f"  Polls: {exec_status.get('poll_count', 0)}\n"
        f"  Reason: {proposed.get('reason', 'N/A')}"
    )

    print(f"\n{summary}")

    return {
        "messages": [HumanMessage(content=summary)],
    }
