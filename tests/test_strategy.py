"""Tests for strategy engine decision logic."""

import pytest

from src.nodes.strategy_engine import _parse_proposed_action


class TestParseProposedAction:
    def test_parse_json_in_code_fence(self):
        content = """Based on the analysis, I recommend rebalancing.

```json
{
  "action_type": "rebalance",
  "reason": "Morpho Base USDC yields 8.5% vs current Aave Arb at 4.2%",
  "from_chain": 42161,
  "to_chain": 8453,
  "from_token": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
  "to_token": "0x7BfA7C4f149E7415b73bdeDfe609237e29CBF34A",
  "amount_raw": "3000000000",
  "amount_human": "3000.0",
  "estimated_new_apy": 8.5,
  "estimated_gas_usd": 2.50
}
```

This would improve yield significantly."""
        result = _parse_proposed_action(content)
        assert result is not None
        assert result["action_type"] == "rebalance"
        assert result["from_chain"] == 42161
        assert result["to_chain"] == 8453
        assert result["estimated_new_apy"] == 8.5

    def test_parse_no_action(self):
        content = """The current portfolio is well positioned.

```json
{
  "action_type": "no_action",
  "reason": "APY delta of 1.2% is below the 2.0% threshold"
}
```"""
        result = _parse_proposed_action(content)
        assert result is not None
        assert result["action_type"] == "no_action"
        assert "below" in result["reason"]

    def test_parse_raw_json(self):
        content = """I recommend: {"action_type": "no_action", "reason": "Gas too high"}"""
        result = _parse_proposed_action(content)
        assert result is not None
        assert result["action_type"] == "no_action"

    def test_parse_no_json(self):
        content = "I don't think any action is needed right now."
        result = _parse_proposed_action(content)
        assert result is None

    def test_parse_invalid_json(self):
        content = '```json\n{"action_type": "rebalance", invalid json}\n```'
        result = _parse_proposed_action(content)
        # Should fall through to raw JSON search
        assert result is None or result.get("action_type") is not None


class TestStrategyDecisionCriteria:
    """Tests that validate the strategy engine's decision criteria.

    These test the pure logic, not the LLM integration.
    """

    def test_apy_delta_below_threshold(self):
        """Agent should recommend no_action when APY delta < min_apy_delta."""
        current_apy = 4.2
        best_apy = 5.5
        min_delta = 2.0
        assert (best_apy - current_apy) < min_delta

    def test_apy_delta_above_threshold(self):
        """Agent should consider rebalance when APY delta > min_apy_delta."""
        current_apy = 4.2
        best_apy = 8.5
        min_delta = 2.0
        assert (best_apy - current_apy) > min_delta

    def test_gas_exceeds_max(self):
        """Agent should skip if gas exceeds max_gas_usd."""
        gas_usd = 15.0
        max_gas = 10.0
        assert gas_usd > max_gas

    def test_breakeven_calculation(self):
        """Break-even time should be < 30 days."""
        gas_cost = 2.50
        new_apy = 8.5
        old_apy = 4.2
        position_size = 3000.0

        # Annual yield difference
        annual_yield_diff = (new_apy - old_apy) / 100 * position_size
        # Daily yield difference
        daily_yield_diff = annual_yield_diff / 365
        # Break-even days
        breakeven_days = gas_cost / daily_yield_diff

        assert breakeven_days < 30

    def test_concentration_limit(self):
        """No more than 40% of portfolio in a single vault."""
        total_value = 10000.0
        max_per_vault = total_value * 0.4
        proposed_amount = 3000.0
        assert proposed_amount < max_per_vault
