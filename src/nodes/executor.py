"""Transaction execution node - signs and sends transactions via Web3."""

from datetime import datetime, timezone

from web3 import Web3

from src.state import YieldFarmState
from src.registry.chains import RPC_ENDPOINTS
from src.tools.onchain_tools import check_allowance, build_approve_tx


def executor(state: YieldFarmState) -> dict:
    """Sign and broadcast the transaction.

    In dry_run mode, logs the transaction details without sending.
    In live mode, handles token approval and tx submission.
    """
    proposed = state.get("proposed_action")
    config = state.get("config", {})

    if not proposed or proposed.get("action_type") == "no_action":
        return {
            "execution_status": {
                "tx_hash": None,
                "lifi_status": "SKIPPED",
                "poll_count": 0,
            }
        }

    quote = proposed.get("lifi_quote", {})
    tx_request = quote.get("transaction_request", {})
    from_chain = proposed["from_chain"]
    wallet = config.get("wallet_address", "")
    private_key = config.get("wallet_private_key", "")

    # DRY RUN MODE
    if config.get("dry_run", True):
        print(f"\n[DRY RUN] Would execute transaction:")
        print(f"  Chain: {from_chain}")
        print(f"  To: {tx_request.get('to', 'N/A')}")
        print(f"  Value: {tx_request.get('value', '0x0')}")
        print(f"  Gas limit: {tx_request.get('gas_limit', 'N/A')}")
        print(f"  Data length: {len(tx_request.get('data', ''))}")

        return {
            "execution_status": {
                "tx_hash": "0xDRY_RUN_" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S"),
                "bridge": quote.get("tool_used", "unknown"),
                "from_chain": from_chain,
                "to_chain": proposed["to_chain"],
                "lifi_status": "DONE",
                "lifi_substatus": "DRY_RUN",
                "poll_count": 0,
                "started_at": datetime.now(timezone.utc).isoformat(),
            }
        }

    # LIVE MODE
    if not private_key:
        return {
            "execution_status": {
                "tx_hash": None,
                "lifi_status": "FAILED",
                "lifi_substatus": "NO_PRIVATE_KEY",
                "poll_count": 0,
                "started_at": datetime.now(timezone.utc).isoformat(),
            }
        }

    rpc_url = config.get("rpcs", {}).get(from_chain, RPC_ENDPOINTS.get(from_chain, ""))
    w3 = Web3(Web3.HTTPProvider(rpc_url))

    spender = tx_request.get("to", "")
    from_token = proposed.get("from_token", "")
    amount_raw = int(proposed.get("amount_raw", "0"))

    # Check and set token approval (exact amount, not infinite)
    if from_token and spender:
        current_allowance = check_allowance(w3, from_token, wallet, spender)
        if current_allowance < amount_raw:
            print(f"  Approving {amount_raw} of {from_token} for {spender}...")
            approve_tx = build_approve_tx(w3, from_token, spender, amount_raw, wallet)
            signed_approve = w3.eth.account.sign_transaction(approve_tx, private_key)
            approve_hash = w3.eth.send_raw_transaction(signed_approve.raw_transaction)
            w3.eth.wait_for_transaction_receipt(approve_hash, timeout=120)
            print(f"  Approval confirmed: {approve_hash.hex()}")

    # Build and send the main transaction
    tx = {
        "from": Web3.to_checksum_address(wallet),
        "to": Web3.to_checksum_address(spender),
        "data": tx_request.get("data", "0x"),
        "value": int(tx_request.get("value", "0x0"), 16) if isinstance(tx_request.get("value"), str) else 0,
        "nonce": w3.eth.get_transaction_count(Web3.to_checksum_address(wallet)),
    }

    gas_limit = tx_request.get("gas_limit")
    if gas_limit:
        tx["gas"] = int(gas_limit) if isinstance(gas_limit, str) else gas_limit
    else:
        tx["gas"] = w3.eth.estimate_gas(tx)

    signed_tx = w3.eth.account.sign_transaction(tx, private_key)
    tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)

    print(f"  Transaction sent: {tx_hash.hex()}")

    return {
        "execution_status": {
            "tx_hash": tx_hash.hex(),
            "bridge": quote.get("tool_used", "unknown"),
            "from_chain": from_chain,
            "to_chain": proposed["to_chain"],
            "lifi_status": "PENDING",
            "lifi_substatus": None,
            "poll_count": 0,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
    }
