"""DeFiLlama yield data tools."""

import requests
from langchain_core.tools import tool

from src.registry.chains import CHAINS

DEFILLAMA_YIELDS_URL = "https://yields.llama.fi/pools"

# Map DeFiLlama chain names to chain IDs
CHAIN_NAME_TO_ID = {
    "Ethereum": 1,
    "Arbitrum": 42161,
    "Base": 8453,
    "Optimism": 10,
    "Polygon": 137,
    "BSC": 56,
}

CHAIN_ID_TO_NAME = {v: k for k, v in CHAIN_NAME_TO_ID.items()}


@tool
def fetch_yield_opportunities(
    target_chains: list[int],
    stablecoins_only: bool = True,
    min_tvl: float = 1_000_000,
    top_n: int = 20,
) -> dict:
    """Fetch top yield vault opportunities from DeFiLlama.

    Retrieves and filters DeFi yield pools across multiple chains, sorted by APY.

    Args:
        target_chains: List of chain IDs to include (e.g. [8453, 42161])
        stablecoins_only: If True, only return stablecoin pools
        min_tvl: Minimum TVL in USD to filter by (default $1M)
        top_n: Number of top results to return (default 20)
    """
    try:
        resp = requests.get(DEFILLAMA_YIELDS_URL, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as e:
        return {"error": f"DeFiLlama API error: {str(e)}", "opportunities": []}

    pools = data.get("data", [])

    target_chain_names = {
        CHAIN_ID_TO_NAME.get(cid) for cid in target_chains
    }
    target_chain_names.discard(None)

    filtered = []
    for pool in pools:
        chain_name = pool.get("chain")
        if chain_name not in target_chain_names:
            continue
        if pool.get("tvlUsd", 0) < min_tvl:
            continue
        if stablecoins_only and not pool.get("stablecoin", False):
            continue

        chain_id = CHAIN_NAME_TO_ID.get(chain_name, 0)
        filtered.append({
            "pool_id": pool.get("pool"),
            "chain": chain_name,
            "chain_id": chain_id,
            "project": pool.get("project"),
            "symbol": pool.get("symbol"),
            "tvl_usd": pool.get("tvlUsd", 0),
            "apy": pool.get("apy", 0),
            "apy_base": pool.get("apyBase", 0),
            "apy_reward": pool.get("apyReward", 0),
            "il_risk": pool.get("ilRisk", "no") == "yes",
            "stablecoin": pool.get("stablecoin", False),
            "exposure": pool.get("exposure"),
            "pool_meta": pool.get("poolMeta"),
            "underlying_tokens": pool.get("underlyingTokens", []),
        })

    filtered.sort(key=lambda x: x["apy"], reverse=True)
    top = filtered[:top_n]

    return {
        "num_opportunities": len(top),
        "total_scanned": len(pools),
        "total_after_filter": len(filtered),
        "opportunities": top,
    }
