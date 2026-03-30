import os
from dotenv import load_dotenv
from src.registry.chains import RPC_ENDPOINTS


def load_config() -> dict:
    """Load agent configuration from environment variables."""
    load_dotenv()

    target_chains_str = os.getenv("TARGET_CHAINS", "1,42161,8453,10,137")
    target_chains = [int(c.strip()) for c in target_chains_str.split(",")]

    rpcs = {}
    rpc_env_map = {
        1: "RPC_ETHEREUM",
        42161: "RPC_ARBITRUM",
        8453: "RPC_BASE",
        10: "RPC_OPTIMISM",
        137: "RPC_POLYGON",
    }
    for chain_id in target_chains:
        env_key = rpc_env_map.get(chain_id)
        if env_key:
            rpcs[chain_id] = os.getenv(env_key, RPC_ENDPOINTS.get(chain_id, ""))
        else:
            rpcs[chain_id] = RPC_ENDPOINTS.get(chain_id, "")

    return {
        "anthropic_api_key": os.getenv("ANTHROPIC_API_KEY", ""),
        "wallet_address": os.getenv("WALLET_ADDRESS", ""),
        "wallet_private_key": os.getenv("WALLET_PRIVATE_KEY", ""),
        "lifi_api_key": os.getenv("LIFI_API_KEY", ""),
        "require_approval": os.getenv("REQUIRE_APPROVAL", "true").lower() == "true",
        "min_apy_delta": float(os.getenv("MIN_APY_DELTA", "2.0")),
        "max_gas_usd": float(os.getenv("MAX_GAS_USD", "10.0")),
        "max_slippage": float(os.getenv("MAX_SLIPPAGE", "0.005")),
        "dry_run": os.getenv("DRY_RUN", "true").lower() == "true",
        "scan_interval_hours": int(os.getenv("SCAN_INTERVAL_HOURS", "6")),
        "target_chains": target_chains,
        "stablecoins_only": os.getenv("STABLECOINS_ONLY", "true").lower() == "true",
        "rpcs": rpcs,
    }
