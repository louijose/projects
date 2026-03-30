"""Integration tests for the full graph execution."""

import json
import os

import pytest

from src.agent import build_graph, should_rebalance, check_completion
from src.state import YieldFarmState


class TestConditionalEdges:
    def test_should_rebalance_with_action(self):
        state = {
            "proposed_action": {
                "action_type": "rebalance",
                "reason": "Better yield available",
            }
        }
        assert should_rebalance(state) == "route_planner"

    def test_should_not_rebalance_no_action(self):
        state = {
            "proposed_action": {
                "action_type": "no_action",
                "reason": "Delta too small",
            }
        }
        result = should_rebalance(state)
        assert result == "__end__"

    def test_should_not_rebalance_none(self):
        state = {"proposed_action": None}
        result = should_rebalance(state)
        assert result == "__end__"

    def test_check_completion_done(self):
        state = {
            "execution_status": {
                "lifi_status": "DONE",
                "poll_count": 5,
            }
        }
        assert check_completion(state) == "log_result"

    def test_check_completion_failed(self):
        state = {
            "execution_status": {
                "lifi_status": "FAILED",
                "poll_count": 3,
            }
        }
        assert check_completion(state) == "error_handler"

    def test_check_completion_timeout(self):
        state = {
            "execution_status": {
                "lifi_status": "PENDING",
                "poll_count": 40,
            }
        }
        assert check_completion(state) == "error_handler"

    def test_check_completion_pending(self):
        state = {
            "execution_status": {
                "lifi_status": "PENDING",
                "poll_count": 5,
            }
        }
        assert check_completion(state) == "status_monitor"


class TestGraphStructure:
    def test_graph_builds(self):
        graph = build_graph()
        assert graph is not None

    def test_graph_has_all_nodes(self):
        graph = build_graph()
        node_names = set(graph.nodes.keys())
        expected = {
            "yield_scout",
            "strategy_engine",
            "route_planner",
            "approval_gate",
            "executor",
            "status_monitor",
            "log_result",
            "error_handler",
        }
        assert expected.issubset(node_names)


class TestNodeFunctions:
    def test_approval_gate_passthrough(self):
        from src.nodes.approval_gate import approval_gate

        state = {
            "proposed_action": {"action_type": "rebalance"},
            "config": {},
        }
        result = approval_gate(state)
        assert result == {}

    def test_status_monitor_dry_run_skip(self):
        from src.nodes.status_monitor import status_monitor

        state = {
            "execution_status": {
                "tx_hash": "0xDRY_RUN_123",
                "lifi_status": "DONE",
                "lifi_substatus": "DRY_RUN",
                "poll_count": 0,
            },
            "config": {"dry_run": True},
        }
        result = status_monitor(state)
        assert result["execution_status"]["lifi_substatus"] == "DRY_RUN"

    def test_error_handler_refunded(self):
        from src.nodes.error_handler import error_handler

        state = {
            "execution_status": {
                "tx_hash": "0xabc",
                "lifi_status": "FAILED",
                "lifi_substatus": "REFUNDED",
                "poll_count": 5,
                "started_at": "2026-03-31T12:00:00Z",
                "bridge": "stargate",
                "from_chain": 42161,
                "to_chain": 8453,
            },
            "proposed_action": {"action_type": "rebalance"},
            "config": {},
        }
        result = error_handler(state)
        assert len(result["messages"]) == 1
        assert "REFUNDED" in result["messages"][0].content

    def test_error_handler_timeout(self):
        from src.nodes.error_handler import error_handler

        state = {
            "execution_status": {
                "tx_hash": "0xabc",
                "lifi_status": "PENDING",
                "lifi_substatus": None,
                "poll_count": 40,
                "started_at": "2026-03-31T12:00:00Z",
                "bridge": "stargate",
                "from_chain": 42161,
                "to_chain": 8453,
            },
            "proposed_action": {"action_type": "rebalance"},
            "config": {},
        }
        result = error_handler(state)
        assert "TIMEOUT" in result["messages"][0].content

    def test_log_result_dry_run(self):
        from src.nodes.log_result import log_result

        state = {
            "execution_status": {
                "tx_hash": "0xDRY_RUN_123",
                "lifi_status": "DONE",
                "lifi_substatus": "DRY_RUN",
                "poll_count": 0,
                "started_at": "2026-03-31T12:00:00Z",
                "bridge": "stargate",
                "from_chain": 42161,
                "to_chain": 8453,
            },
            "proposed_action": {
                "action_type": "rebalance",
                "reason": "Test rebalance",
                "amount_human": "3000.0",
                "estimated_new_apy": 8.5,
                "estimated_gas_usd": 1.50,
            },
            "config": {},
        }
        result = log_result(state)
        assert "DRY RUN" in result["messages"][0].content


class TestRegistry:
    def test_vault_registry(self):
        from src.registry.vaults import VAULT_REGISTRY, get_vault_tokens_for_chain

        assert len(VAULT_REGISTRY) > 0
        base_vaults = get_vault_tokens_for_chain(8453)
        assert len(base_vaults) > 0
        assert base_vaults[0]["protocol"] == "morpho"

    def test_stablecoins(self):
        from src.registry.tokens import STABLECOINS

        assert 1 in STABLECOINS
        assert "USDC" in STABLECOINS[1]
        assert 8453 in STABLECOINS

    def test_chains(self):
        from src.registry.chains import CHAINS, CHAIN_NAMES

        assert CHAINS["ethereum"] == 1
        assert CHAIN_NAMES[1] == "ethereum"


class TestConfig:
    def test_load_config_defaults(self, monkeypatch):
        # Clear any existing env vars
        for key in ["ANTHROPIC_API_KEY", "WALLET_ADDRESS", "WALLET_PRIVATE_KEY",
                     "DRY_RUN", "MIN_APY_DELTA", "MAX_GAS_USD"]:
            monkeypatch.delenv(key, raising=False)

        from src.config import load_config
        config = load_config()

        assert config["dry_run"] is True
        assert config["min_apy_delta"] == 2.0
        assert config["max_gas_usd"] == 10.0
        assert config["max_slippage"] == 0.005
        assert 8453 in config["target_chains"]


class TestFormatting:
    def test_format_portfolio_empty(self):
        from src.utils.formatting import format_portfolio
        result = format_portfolio({"positions": []})
        assert "No positions" in result

    def test_format_yields(self):
        from src.utils.formatting import format_yields
        opps = [
            {
                "project": "morpho",
                "symbol": "USDC",
                "chain": "Base",
                "apy": 8.5,
                "apy_base": 5.2,
                "apy_reward": 3.3,
                "tvl_usd": 150000000,
            }
        ]
        result = format_yields(opps)
        assert "morpho" in result
        assert "8.50%" in result

    def test_format_proposal_no_action(self):
        from src.utils.formatting import format_proposal
        result = format_proposal({"action_type": "no_action", "reason": "test"})
        assert "No action" in result
