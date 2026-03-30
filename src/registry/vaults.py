VAULT_REGISTRY = {
    # Morpho
    "morpho_usdc_base": {
        "chain_id": 8453,
        "vault_token": "0x7BfA7C4f149E7415b73bdeDfe609237e29CBF34A",
        "underlying": "USDC",
        "protocol": "morpho",
        "description": "Morpho Blue USDC vault on Base",
    },
    # Aave V3
    "aave_usdc_arbitrum": {
        "chain_id": 42161,
        "vault_token": "0x724dc807b04555b71ed48a6896b6F41593b8C637",
        "underlying": "USDC",
        "protocol": "aave-v3",
        "description": "Aave V3 aUSDC on Arbitrum",
    },
    "aave_usdc_optimism": {
        "chain_id": 10,
        "vault_token": "0x625E7708f30cA75bfd92586e17077590C60eb4cD",
        "underlying": "USDC",
        "protocol": "aave-v3",
        "description": "Aave V3 aUSDC on Optimism",
    },
    "aave_usdc_polygon": {
        "chain_id": 137,
        "vault_token": "0x625E7708f30cA75bfd92586e17077590C60eb4cD",
        "underlying": "USDC",
        "protocol": "aave-v3",
        "description": "Aave V3 aUSDC on Polygon",
    },
    "aave_usdc_ethereum": {
        "chain_id": 1,
        "vault_token": "0x98C23E9d8f34FEFb1B7BD6a91B7FF122F4e16F5c",
        "underlying": "USDC",
        "protocol": "aave-v3",
        "description": "Aave V3 aUSDC on Ethereum",
    },
}


def get_vault_tokens_for_chain(chain_id: int) -> list[dict]:
    """Get all known vault tokens for a given chain."""
    return [
        {**v, "key": k}
        for k, v in VAULT_REGISTRY.items()
        if v["chain_id"] == chain_id
    ]


def get_all_vault_addresses() -> dict[int, list[str]]:
    """Get vault token addresses grouped by chain_id."""
    result: dict[int, list[str]] = {}
    for v in VAULT_REGISTRY.values():
        result.setdefault(v["chain_id"], []).append(v["vault_token"])
    return result


def format_vault_registry() -> str:
    """Format vault registry for LLM consumption."""
    lines = []
    for key, v in VAULT_REGISTRY.items():
        lines.append(
            f"- {key}: {v['protocol']} {v['underlying']} on chain {v['chain_id']} "
            f"(vault token: {v['vault_token']})"
        )
    return "\n".join(lines)
