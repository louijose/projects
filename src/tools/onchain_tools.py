"""On-chain tools for reading balances and sending transactions via Web3."""

from langchain_core.tools import tool
from web3 import Web3

from src.registry.chains import RPC_ENDPOINTS, CHAIN_NAMES
from src.registry.tokens import STABLECOINS, ERC20_ABI
from src.registry.vaults import get_all_vault_addresses


def _get_web3(chain_id: int, rpcs: dict = None) -> Web3:
    """Get a Web3 instance for the given chain."""
    rpc_url = (rpcs or {}).get(chain_id, RPC_ENDPOINTS.get(chain_id, ""))
    if not rpc_url:
        raise ValueError(f"No RPC endpoint configured for chain {chain_id}")
    return Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 15}))


def _read_balance(w3: Web3, token_address: str, wallet: str) -> int:
    """Read ERC20 balance for a wallet."""
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(token_address),
        abi=ERC20_ABI,
    )
    return contract.functions.balanceOf(Web3.to_checksum_address(wallet)).call()


def _read_decimals(w3: Web3, token_address: str) -> int:
    """Read token decimals."""
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(token_address),
        abi=ERC20_ABI,
    )
    return contract.functions.decimals().call()


def _read_symbol(w3: Web3, token_address: str) -> str:
    """Read token symbol."""
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(token_address),
        abi=ERC20_ABI,
    )
    try:
        return contract.functions.symbol().call()
    except Exception:
        return "UNKNOWN"


@tool
def get_portfolio_balances(
    wallet_address: str,
    target_chains: list[int],
    rpcs: dict = None,
) -> dict:
    """Get current token balances across all target chains for a wallet.

    Checks native token, stablecoin, and known vault token balances on each chain.

    Args:
        wallet_address: The wallet address to check balances for
        target_chains: List of chain IDs to scan
        rpcs: Optional dict of chain_id -> rpc_url overrides
    """
    if not wallet_address:
        return {"error": "No wallet address configured", "positions": [], "total_value_usd": 0}

    vault_addresses = get_all_vault_addresses()
    positions = []

    for chain_id in target_chains:
        try:
            w3 = _get_web3(chain_id, rpcs)
        except ValueError:
            continue

        chain_name = CHAIN_NAMES.get(chain_id, f"chain-{chain_id}")

        # Check stablecoin balances
        chain_stables = STABLECOINS.get(chain_id, {})
        for symbol, address in chain_stables.items():
            try:
                balance = _read_balance(w3, address, wallet_address)
                if balance > 0:
                    decimals = _read_decimals(w3, address)
                    positions.append({
                        "chain_id": chain_id,
                        "chain_name": chain_name,
                        "token_address": address,
                        "token_symbol": symbol,
                        "balance_raw": str(balance),
                        "balance_human": str(balance / (10 ** decimals)),
                        "decimals": decimals,
                        "is_vault_token": False,
                        "vault_protocol": None,
                        "current_apy": None,
                    })
            except Exception:
                continue

        # Check vault token balances
        chain_vaults = vault_addresses.get(chain_id, [])
        for vault_addr in chain_vaults:
            try:
                balance = _read_balance(w3, vault_addr, wallet_address)
                if balance > 0:
                    decimals = _read_decimals(w3, vault_addr)
                    symbol = _read_symbol(w3, vault_addr)
                    positions.append({
                        "chain_id": chain_id,
                        "chain_name": chain_name,
                        "token_address": vault_addr,
                        "token_symbol": symbol,
                        "balance_raw": str(balance),
                        "balance_human": str(balance / (10 ** decimals)),
                        "decimals": decimals,
                        "is_vault_token": True,
                        "vault_protocol": None,
                        "current_apy": None,
                    })
            except Exception:
                continue

    return {
        "positions": positions,
        "total_value_usd": 0.0,  # Would need price oracle for accurate value
        "num_chains_scanned": len(target_chains),
    }


def check_allowance(
    w3: Web3,
    token_address: str,
    owner: str,
    spender: str,
) -> int:
    """Check ERC20 token allowance."""
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(token_address),
        abi=ERC20_ABI,
    )
    return contract.functions.allowance(
        Web3.to_checksum_address(owner),
        Web3.to_checksum_address(spender),
    ).call()


def build_approve_tx(
    w3: Web3,
    token_address: str,
    spender: str,
    amount: int,
    owner: str,
) -> dict:
    """Build an ERC20 approve transaction."""
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(token_address),
        abi=ERC20_ABI,
    )
    return contract.functions.approve(
        Web3.to_checksum_address(spender),
        amount,
    ).build_transaction({
        "from": Web3.to_checksum_address(owner),
        "nonce": w3.eth.get_transaction_count(Web3.to_checksum_address(owner)),
        "gas": 100_000,
    })
