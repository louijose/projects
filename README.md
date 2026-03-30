# Yield Farming Agent

An autonomous yield farming agent that uses **LangGraph** for orchestration and **LI.FI's REST API + Composer** for cross-chain execution. The agent monitors DeFi yields across chains, identifies optimal vault/lending opportunities, and executes rebalancing by moving funds cross-chain and depositing into the highest-yield protocols -- all through LI.FI's unified API.

Built for the **LI.FI AI Agent Hackathon**.

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│  Scheduler   │────>│  LangGraph   │────>│  LI.FI API      │
│  (APScheduler│     │  StateGraph  │     │  /quote          │
│   or manual) │     │              │     │  /advanced/routes│
└─────────────┘     │  ┌────────┐  │     │  /status         │
                    │  │ Yield  │  │     └─────────────────┘
                    │  │ Scout  │  │
                    │  └───┬────┘  │     ┌─────────────────┐
                    │      │       │     │  DeFiLlama API   │
                    │  ┌───▼────┐  │────>│  /pools           │
                    │  │Strategy│  │     └─────────────────┘
                    │  │ Engine │  │
                    │  └───┬────┘  │     ┌─────────────────┐
                    │      │       │     │  On-chain (RPC)  │
                    │  ┌───▼────┐  │────>│  balances, tx    │
                    │  │Execute │  │     └─────────────────┘
                    │  │  Gate  │  │
                    │  └───┬────┘  │
                    │      │       │
                    │  ┌───▼────┐  │
                    │  │Monitor │  │
                    │  └────────┘  │
                    └──────────────┘
```

### LangGraph Flow

```
START → yield_scout → strategy_engine → [conditional]
                                            ├── no_action → END
                                            └── rebalance → route_planner → approval_gate → executor → status_monitor → [conditional]
                                                                                                                            ├── DONE → log_result → END
                                                                                                                            ├── FAILED → error_handler → END
                                                                                                                            └── PENDING → status_monitor (loop)
```

## LI.FI Integration

This agent demonstrates deep integration with LI.FI as part of its core decision-making and execution loop:

| API Endpoint | Usage |
|---|---|
| `GET /v1/quote` | Get cross-chain swap/bridge quotes with full transaction data |
| `POST /v1/advanced/routes` | Compare multiple routes to find optimal path |
| `GET /v1/status` | Track cross-chain transfer completion in real-time |
| `GET /v1/token` | Verify token details and pricing |
| `GET /v1/chains` | Discover supported chains |

**LI.FI Composer**: The agent deposits into DeFi vaults (Morpho, Aave, etc.) by setting `toToken` to the vault token address in LI.FI API calls. This enables single-transaction cross-chain bridge + vault deposit via Composer.

All API calls include `integrator=yield-farm-agent`.

## Tech Stack

| Component | Choice |
|---|---|
| Agent framework | LangGraph (Python) |
| LLM | Claude Sonnet 4 via `langchain-anthropic` |
| Cross-chain execution | LI.FI REST API |
| Yield data | DeFiLlama Yields API |
| On-chain reads | Web3.py + public RPCs |
| State persistence | SQLite via `langgraph-checkpoint-sqlite` |
| Scheduling | APScheduler |

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env with your API keys and wallet config
```

Required:
- `ANTHROPIC_API_KEY` - Claude API key
- `WALLET_ADDRESS` - Your wallet address (for balance reads)

Optional (for live trading):
- `WALLET_PRIVATE_KEY` - For signing transactions (NEVER commit this)
- `LIFI_API_KEY` - For higher rate limits

### 3. Run

**Manual single run** (recommended to start):
```bash
python cli.py
```

**Interactive mode** (with human approval):
```bash
python interactive.py
```

**Scheduled mode** (periodic scanning):
```bash
python scheduler.py
```

## Configuration

| Variable | Default | Description |
|---|---|---|
| `DRY_RUN` | `true` | If true, simulates transactions without sending |
| `MIN_APY_DELTA` | `2.0` | Minimum APY improvement (%) to trigger rebalance |
| `MAX_GAS_USD` | `10.0` | Skip if gas exceeds this amount |
| `MAX_SLIPPAGE` | `0.005` | Maximum slippage tolerance (0.5%) |
| `REQUIRE_APPROVAL` | `true` | Enable human-in-the-loop approval |
| `TARGET_CHAINS` | `1,42161,8453,10,137` | Chain IDs to monitor |
| `STABLECOINS_ONLY` | `true` | Only consider stablecoin vaults |
| `SCAN_INTERVAL_HOURS` | `6` | Hours between scheduled scans |

## Strategy Rules

The LLM strategy engine follows these rules:
1. Only rebalance if APY improvement > `MIN_APY_DELTA` after gas costs
2. Gas costs must be under `MAX_GAS_USD`
3. Prefer protocols with TVL > $10M
4. Prefer stablecoin vaults (no impermanent loss)
5. Break-even time must be < 30 days
6. Max 40% of portfolio in a single vault
7. Prefer Composer-compatible vaults

## Security

- `DRY_RUN=true` by default -- must explicitly opt-in for live trading
- Exact token approvals (not infinite)
- Private keys never logged or printed
- Rate limiting with exponential backoff on LI.FI API calls
- Trade history logged to `data/trades_log.json`

## Testing

```bash
python -m pytest tests/ -v
```

## Project Structure

```
├── src/
│   ├── agent.py              # Main LangGraph definition
│   ├── state.py              # State schema
│   ├── config.py             # Environment config
│   ├── nodes/                # Graph node implementations
│   │   ├── yield_scout.py    # Data gathering
│   │   ├── strategy_engine.py # LLM reasoning
│   │   ├── route_planner.py  # LI.FI route comparison
│   │   ├── approval_gate.py  # Human-in-the-loop
│   │   ├── executor.py       # Web3 tx execution
│   │   ├── status_monitor.py # LI.FI status polling
│   │   ├── log_result.py     # Success logging
│   │   └── error_handler.py  # Failure handling
│   ├── tools/                # LangChain tool definitions
│   │   ├── lifi_tools.py     # LI.FI API tools
│   │   ├── defi_tools.py     # DeFiLlama tools
│   │   └── onchain_tools.py  # Web3 balance/tx tools
│   ├── registry/             # Token & vault registries
│   └── utils/                # Formatting & logging helpers
├── cli.py                    # Manual run entry point
├── scheduler.py              # Scheduled run entry point
├── interactive.py            # Interactive approval entry point
└── tests/                    # Test suite with fixtures
```
