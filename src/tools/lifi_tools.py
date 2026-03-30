"""LI.FI REST API tools for cross-chain swaps, bridges, and vault deposits."""

import time
import requests
from langchain_core.tools import tool

LIFI_BASE_URL = "https://li.quest/v1"
INTEGRATOR = "yield-farm-agent"
MAX_RETRIES = 3
BASE_BACKOFF = 1.0


def _lifi_request(method: str, endpoint: str, params: dict = None, json_body: dict = None) -> dict:
    """Make a request to the LI.FI API with retry and rate-limit handling."""
    url = f"{LIFI_BASE_URL}/{endpoint}"
    for attempt in range(MAX_RETRIES):
        try:
            if method == "GET":
                resp = requests.get(url, params=params, timeout=30)
            else:
                resp = requests.post(url, json=json_body, timeout=30)

            if resp.status_code == 429:
                wait = BASE_BACKOFF * (2 ** attempt)
                time.sleep(wait)
                continue

            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.Timeout:
            if attempt < MAX_RETRIES - 1:
                time.sleep(BASE_BACKOFF * (2 ** attempt))
                continue
            return {"error": f"Request to {endpoint} timed out after {MAX_RETRIES} retries"}
        except requests.exceptions.RequestException as e:
            return {"error": f"LI.FI API error: {str(e)}"}
    return {"error": f"Rate limited after {MAX_RETRIES} retries"}


@tool
def get_lifi_quote(
    from_chain: int,
    to_chain: int,
    from_token: str,
    to_token: str,
    from_amount: str,
    from_address: str,
    slippage: float = 0.005,
) -> dict:
    """Get a quote for a cross-chain swap/bridge/vault-deposit via LI.FI.

    Use this to get transaction data for moving tokens across chains or depositing
    into DeFi vaults via LI.FI Composer. Set to_token to a vault token address
    to deposit directly into a vault.

    Args:
        from_chain: Source chain ID (e.g. 42161 for Arbitrum)
        to_chain: Destination chain ID (e.g. 8453 for Base)
        from_token: Source token contract address
        to_token: Destination token address (use vault token for Composer deposits)
        from_amount: Amount in smallest unit (e.g. "1000000" for 1 USDC)
        from_address: Wallet address sending the transaction
        slippage: Max slippage tolerance (default 0.5%)
    """
    params = {
        "fromChain": from_chain,
        "toChain": to_chain,
        "fromToken": from_token,
        "toToken": to_token,
        "fromAmount": from_amount,
        "fromAddress": from_address,
        "slippage": slippage,
        "integrator": INTEGRATOR,
    }
    result = _lifi_request("GET", "quote", params=params)

    if "error" in result:
        return result

    try:
        estimate = result.get("estimate", {})
        tx_request = result.get("transactionRequest", {})
        return {
            "tool_used": result.get("tool", "unknown"),
            "from_amount": estimate.get("fromAmount", "0"),
            "to_amount": estimate.get("toAmount", "0"),
            "to_amount_min": estimate.get("toAmountMin", "0"),
            "gas_costs_usd": sum(
                float(gc.get("amountUSD", "0"))
                for gc in estimate.get("gasCosts", [])
            ),
            "fee_costs_usd": sum(
                float(fc.get("amountUSD", "0"))
                for fc in estimate.get("feeCosts", [])
            ),
            "execution_duration": estimate.get("executionDuration", 0),
            "transaction_request": {
                "to": tx_request.get("to", ""),
                "data": tx_request.get("data", ""),
                "value": tx_request.get("value", "0x0"),
                "gas_limit": tx_request.get("gasLimit", ""),
                "gas_price": tx_request.get("gasPrice", ""),
            },
            "full_response": result,
        }
    except (KeyError, TypeError) as e:
        return {"error": f"Failed to parse LI.FI quote response: {e}"}


@tool
def get_lifi_routes(
    from_chain: int,
    to_chain: int,
    from_token: str,
    to_token: str,
    from_amount: str,
    from_address: str,
    slippage: float = 0.005,
) -> dict:
    """Compare multiple route options for a cross-chain transfer via LI.FI.

    Returns up to 5 routes ranked by recommendation score, showing output amounts,
    gas costs, bridges/DEXs used, and execution time for each route.

    Args:
        from_chain: Source chain ID
        to_chain: Destination chain ID
        from_token: Source token address
        to_token: Destination token address (use vault token for Composer)
        from_amount: Amount in smallest unit
        from_address: Wallet address
        slippage: Max slippage tolerance (default 0.5%)
    """
    body = {
        "fromChainId": from_chain,
        "toChainId": to_chain,
        "fromTokenAddress": from_token,
        "toTokenAddress": to_token,
        "fromAmount": from_amount,
        "fromAddress": from_address,
        "options": {
            "slippage": slippage,
            "order": "RECOMMENDED",
            "integrator": INTEGRATOR,
        },
    }
    result = _lifi_request("POST", "advanced/routes", json_body=body)

    if "error" in result:
        return result

    routes = result.get("routes", [])
    if not routes:
        return {"error": "No routes found. Try increasing slippage or using a smaller amount."}

    parsed_routes = []
    for i, route in enumerate(routes[:5]):
        steps = route.get("steps", [])
        tools_used = []
        for step in steps:
            tool_name = step.get("tool", "unknown")
            if tool_name not in tools_used:
                tools_used.append(tool_name)

        gas_usd = sum(
            float(gc.get("amountUSD", "0"))
            for step in steps
            for gc in step.get("estimate", {}).get("gasCosts", [])
        )

        parsed_routes.append({
            "route_index": i,
            "to_amount": route.get("toAmount", "0"),
            "to_amount_min": route.get("toAmountMin", "0"),
            "to_amount_usd": route.get("toAmountUSD", "0"),
            "gas_cost_usd": gas_usd,
            "num_steps": len(steps),
            "tools_used": tools_used,
            "execution_duration_seconds": sum(
                step.get("estimate", {}).get("executionDuration", 0)
                for step in steps
            ),
            "tags": route.get("tags", []),
        })

    return {
        "num_routes": len(parsed_routes),
        "routes": parsed_routes,
        "full_response": result,
    }


@tool
def check_transfer_status(
    tx_hash: str,
    bridge: str,
    from_chain: int,
    to_chain: int,
) -> dict:
    """Poll LI.FI for the status of a cross-chain transfer.

    Returns status (NOT_FOUND, PENDING, DONE, FAILED) and substatus details.
    NOT_FOUND is normal for the first few polls after submitting a transaction.

    Args:
        tx_hash: Transaction hash of the bridge/swap transaction
        bridge: Bridge name from the quote response (e.g. "stargate", "across")
        from_chain: Source chain ID
        to_chain: Destination chain ID
    """
    params = {
        "txHash": tx_hash,
        "bridge": bridge,
        "fromChain": from_chain,
        "toChain": to_chain,
    }
    result = _lifi_request("GET", "status", params=params)

    if "error" in result:
        return result

    receiving = result.get("receiving", {})
    return {
        "status": result.get("status", "UNKNOWN"),
        "substatus": result.get("substatus"),
        "substatusMessage": result.get("substatusMessage"),
        "from_chain": result.get("sending", {}).get("chainId"),
        "to_chain": receiving.get("chainId"),
        "receiving_amount": receiving.get("amount"),
        "receiving_token": receiving.get("token", {}).get("symbol"),
        "tx_hash": result.get("receiving", {}).get("txHash"),
    }


@tool
def get_supported_chains(chain_types: str = "EVM") -> dict:
    """List all chains supported by LI.FI.

    Args:
        chain_types: Filter by chain type (default "EVM")
    """
    params = {"chainTypes": chain_types}
    result = _lifi_request("GET", "chains", params=params)

    if "error" in result:
        return result

    chains = result.get("chains", [])
    return {
        "num_chains": len(chains),
        "chains": [
            {
                "id": c.get("id"),
                "key": c.get("key"),
                "name": c.get("name"),
                "chain_type": c.get("chainType"),
            }
            for c in chains
        ],
    }


@tool
def get_token_info(chain: int, token: str) -> dict:
    """Get details about a specific token on a chain.

    Args:
        chain: Chain ID (e.g. 8453 for Base)
        token: Token contract address or symbol
    """
    params = {"chain": chain, "token": token}
    result = _lifi_request("GET", "token", params=params)

    if "error" in result:
        return result

    return {
        "address": result.get("address"),
        "symbol": result.get("symbol"),
        "decimals": result.get("decimals"),
        "name": result.get("name"),
        "price_usd": result.get("priceUSD"),
        "chain_id": result.get("chainId"),
    }
