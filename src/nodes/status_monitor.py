"""Status monitoring node - polls LI.FI for transfer completion."""

import time

from src.state import YieldFarmState
from src.tools.lifi_tools import check_transfer_status

POLL_INTERVAL_SECONDS = 15


def status_monitor(state: YieldFarmState) -> dict:
    """Poll LI.FI /status for cross-chain transfer completion.

    Sleeps POLL_INTERVAL_SECONDS between polls. The graph conditional edge
    handles looping back to this node or routing to log_result/error_handler.
    """
    exec_status = state.get("execution_status", {})

    # Skip polling for dry runs or already completed
    if exec_status.get("lifi_substatus") == "DRY_RUN":
        return {"execution_status": exec_status}

    if exec_status.get("lifi_status") in ("DONE", "FAILED", "SKIPPED"):
        return {"execution_status": exec_status}

    tx_hash = exec_status.get("tx_hash")
    if not tx_hash:
        exec_status["lifi_status"] = "FAILED"
        exec_status["lifi_substatus"] = "NO_TX_HASH"
        return {"execution_status": exec_status}

    # Wait before polling (except first poll)
    poll_count = exec_status.get("poll_count", 0)
    if poll_count > 0:
        time.sleep(POLL_INTERVAL_SECONDS)

    # Poll LI.FI status
    result = check_transfer_status.invoke({
        "tx_hash": tx_hash,
        "bridge": exec_status.get("bridge", ""),
        "from_chain": exec_status.get("from_chain", 0),
        "to_chain": exec_status.get("to_chain", 0),
    })

    new_status = result.get("status", "PENDING")
    new_substatus = result.get("substatus")

    print(f"  [Poll #{poll_count + 1}] Status: {new_status} | Substatus: {new_substatus}")

    return {
        "execution_status": {
            **exec_status,
            "lifi_status": new_status,
            "lifi_substatus": new_substatus,
            "poll_count": poll_count + 1,
        }
    }
