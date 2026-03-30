"""LLM reasoning node - decides whether to rebalance."""

import json
import re

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage

from src.state import YieldFarmState
from src.tools.lifi_tools import get_lifi_quote, get_lifi_routes, get_token_info
from src.registry.vaults import format_vault_registry

STRATEGY_SYSTEM_PROMPT = """You are an autonomous yield farming strategist. Analyze the portfolio and yield data provided, then decide whether to rebalance.

DECISION CRITERIA:
1. Only rebalance if the APY improvement exceeds {min_apy_delta}% after accounting for gas costs
2. Gas costs must be under ${max_gas_usd} USD
3. Prefer protocols with TVL > $10M (lower smart contract risk)
4. Prefer stablecoin vaults (no impermanent loss)
5. Consider the time to break even: (gas_cost / (new_apy - old_apy) * position_size) should be < 30 days
6. Never put more than 40% of total portfolio into a single vault
7. Prefer Composer-compatible vaults (can deposit in a single tx via LI.FI)

AVAILABLE COMPOSER VAULTS:
{vault_registry}

ACTIONS YOU CAN TAKE:
- Call get_lifi_quote to check feasibility and cost of a specific move
- Call get_lifi_routes to compare multiple paths
- Call get_token_info to verify token details
- Recommend "no_action" with an explanation
- Recommend a specific rebalance with full details

When recommending a rebalance, output a JSON block with:
```json
{{
  "action_type": "rebalance",
  "reason": "...",
  "from_chain": <int>,
  "to_chain": <int>,
  "from_token": "<address>",
  "to_token": "<vault_token_address>",
  "amount_raw": "<smallest_unit>",
  "amount_human": "<human_readable>",
  "estimated_new_apy": <float>,
  "estimated_gas_usd": <float>
}}
```

When recommending no action:
```json
{{
  "action_type": "no_action",
  "reason": "..."
}}
```

The wallet address is: {wallet_address}
"""


def _parse_proposed_action(content: str) -> dict | None:
    """Extract JSON action block from LLM response."""
    # Try to find JSON block in markdown code fences
    json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except json.JSONDecodeError:
            pass

    # Try to find raw JSON object
    json_match = re.search(r'\{\s*"action_type".*?\}', content, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(0))
        except json.JSONDecodeError:
            pass

    return None


def strategy_engine(state: YieldFarmState) -> dict:
    """LLM reasons about portfolio and yield data, decides whether to rebalance."""
    config = state.get("config", {})

    system_prompt = STRATEGY_SYSTEM_PROMPT.format(
        min_apy_delta=config.get("min_apy_delta", 2.0),
        max_gas_usd=config.get("max_gas_usd", 10.0),
        vault_registry=format_vault_registry(),
        wallet_address=config.get("wallet_address", "not configured"),
    )

    llm = ChatAnthropic(
        model="claude-sonnet-4-20250514",
        api_key=config.get("anthropic_api_key", ""),
        max_tokens=4096,
    )

    # Bind LI.FI tools so the LLM can call them during reasoning
    tools = [get_lifi_quote, get_lifi_routes, get_token_info]
    llm_with_tools = llm.bind_tools(tools)

    # Build message history with system prompt
    messages = [SystemMessage(content=system_prompt)] + list(state.get("messages", []))

    # Invoke LLM - it may call tools in a ReAct loop
    response = llm_with_tools.invoke(messages)

    # Parse the proposed action from the LLM's response
    proposed_action = None
    if hasattr(response, "content") and isinstance(response.content, str):
        proposed_action = _parse_proposed_action(response.content)
    elif hasattr(response, "content") and isinstance(response.content, list):
        # Handle structured content blocks
        text_parts = [
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in response.content
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        full_text = "\n".join(text_parts)
        proposed_action = _parse_proposed_action(full_text)

    return {
        "messages": [response],
        "proposed_action": proposed_action,
    }
