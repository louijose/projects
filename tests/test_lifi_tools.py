"""Tests for LI.FI API tools with mocked HTTP responses."""

import json
import os

import pytest

from src.tools.lifi_tools import (
    get_lifi_quote,
    get_lifi_routes,
    check_transfer_status,
    get_supported_chains,
    get_token_info,
)

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def load_fixture(name):
    with open(os.path.join(FIXTURES_DIR, name)) as f:
        return json.load(f)


class TestGetLifiQuote:
    def test_successful_quote(self, mocker):
        mock_response = mocker.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = load_fixture("mock_quote.json")
        mock_response.raise_for_status = mocker.Mock()
        mocker.patch("src.tools.lifi_tools.requests.get", return_value=mock_response)

        result = get_lifi_quote.invoke({
            "from_chain": 42161,
            "to_chain": 8453,
            "from_token": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
            "to_token": "0x7BfA7C4f149E7415b73bdeDfe609237e29CBF34A",
            "from_amount": "3000000000",
            "from_address": "0x1234567890abcdef1234567890abcdef12345678",
        })

        assert "error" not in result
        assert result["tool_used"] == "stargate"
        assert result["from_amount"] == "3000000000"
        assert result["to_amount"] == "2995000000"
        assert result["gas_costs_usd"] == 1.50
        assert result["fee_costs_usd"] == 1.80
        assert result["transaction_request"]["to"] == "0xContractAddress"

    def test_no_route_found(self, mocker):
        import requests as req
        mock_response = mocker.Mock()
        mock_response.status_code = 404
        mock_response.raise_for_status.side_effect = req.exceptions.HTTPError("Not Found")
        mocker.patch("src.tools.lifi_tools.requests.get", return_value=mock_response)

        result = get_lifi_quote.invoke({
            "from_chain": 42161,
            "to_chain": 8453,
            "from_token": "0xInvalidToken",
            "to_token": "0xInvalidToken",
            "from_amount": "1000000",
            "from_address": "0x1234567890abcdef1234567890abcdef12345678",
        })

        assert "error" in result

    def test_rate_limited(self, mocker):
        mock_429 = mocker.Mock()
        mock_429.status_code = 429

        mock_ok = mocker.Mock()
        mock_ok.status_code = 200
        mock_ok.json.return_value = load_fixture("mock_quote.json")
        mock_ok.raise_for_status = mocker.Mock()

        mocker.patch(
            "src.tools.lifi_tools.requests.get",
            side_effect=[mock_429, mock_429, mock_ok],
        )
        mocker.patch("src.tools.lifi_tools.time.sleep")

        result = get_lifi_quote.invoke({
            "from_chain": 42161,
            "to_chain": 8453,
            "from_token": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
            "to_token": "0x7BfA7C4f149E7415b73bdeDfe609237e29CBF34A",
            "from_amount": "3000000000",
            "from_address": "0x1234567890abcdef1234567890abcdef12345678",
        })

        assert "error" not in result
        assert result["tool_used"] == "stargate"


class TestGetLifiRoutes:
    def test_successful_routes(self, mocker):
        mock_response = mocker.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = load_fixture("mock_routes.json")
        mock_response.raise_for_status = mocker.Mock()
        mocker.patch("src.tools.lifi_tools.requests.post", return_value=mock_response)

        result = get_lifi_routes.invoke({
            "from_chain": 42161,
            "to_chain": 8453,
            "from_token": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
            "to_token": "0x7BfA7C4f149E7415b73bdeDfe609237e29CBF34A",
            "from_amount": "3000000000",
            "from_address": "0x1234567890abcdef1234567890abcdef12345678",
        })

        assert "error" not in result
        assert result["num_routes"] == 3
        assert result["routes"][0]["tools_used"] == ["stargate"]
        assert result["routes"][0]["gas_cost_usd"] == 1.50
        assert result["routes"][1]["num_steps"] == 2
        assert result["routes"][1]["tools_used"] == ["across", "morpho"]

    def test_no_routes_found(self, mocker):
        mock_response = mocker.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"routes": []}
        mock_response.raise_for_status = mocker.Mock()
        mocker.patch("src.tools.lifi_tools.requests.post", return_value=mock_response)

        result = get_lifi_routes.invoke({
            "from_chain": 42161,
            "to_chain": 8453,
            "from_token": "0xInvalid",
            "to_token": "0xInvalid",
            "from_amount": "1000000",
            "from_address": "0x1234567890abcdef1234567890abcdef12345678",
        })

        assert "error" in result


class TestCheckTransferStatus:
    def test_status_progression(self, mocker):
        statuses = load_fixture("mock_status.json")

        for expected_status in statuses:
            mock_response = mocker.Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = expected_status
            mock_response.raise_for_status = mocker.Mock()
            mocker.patch("src.tools.lifi_tools.requests.get", return_value=mock_response)

            result = check_transfer_status.invoke({
                "tx_hash": "0xabc123",
                "bridge": "stargate",
                "from_chain": 42161,
                "to_chain": 8453,
            })

            assert result["status"] == expected_status["status"]


class TestGetSupportedChains:
    def test_successful_chains(self, mocker):
        mock_response = mocker.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "chains": [
                {"id": 1, "key": "eth", "name": "Ethereum", "chainType": "EVM"},
                {"id": 42161, "key": "arb", "name": "Arbitrum", "chainType": "EVM"},
                {"id": 8453, "key": "bas", "name": "Base", "chainType": "EVM"},
            ]
        }
        mock_response.raise_for_status = mocker.Mock()
        mocker.patch("src.tools.lifi_tools.requests.get", return_value=mock_response)

        result = get_supported_chains.invoke({"chain_types": "EVM"})

        assert result["num_chains"] == 3
        assert result["chains"][0]["id"] == 1


class TestGetTokenInfo:
    def test_successful_token_info(self, mocker):
        mock_response = mocker.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "address": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
            "symbol": "USDC",
            "decimals": 6,
            "name": "USD Coin",
            "priceUSD": "1.0",
            "chainId": 42161,
        }
        mock_response.raise_for_status = mocker.Mock()
        mocker.patch("src.tools.lifi_tools.requests.get", return_value=mock_response)

        result = get_token_info.invoke({
            "chain": 42161,
            "token": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
        })

        assert result["symbol"] == "USDC"
        assert result["decimals"] == 6
        assert result["price_usd"] == "1.0"
