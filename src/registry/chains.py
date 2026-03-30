CHAINS = {
    "ethereum": 1,
    "arbitrum": 42161,
    "base": 8453,
    "optimism": 10,
    "polygon": 137,
    "bsc": 56,
}

CHAIN_NAMES = {v: k for k, v in CHAINS.items()}

RPC_ENDPOINTS = {
    1: "https://eth.llamarpc.com",
    42161: "https://arb1.arbitrum.io/rpc",
    8453: "https://mainnet.base.org",
    10: "https://mainnet.optimism.io",
    137: "https://polygon-rpc.com",
}
