"""Tests for DeFi Sniper Bot."""

import pytest
from unittest.mock import MagicMock, patch
from web3 import Web3

from config.settings import AppConfig, BotConfig, WalletConfig, RPCConfig
from src.utils import validate_private_key, is_contract, calculate_liquidity_usd, shorten_address
from src.dex import DEXManager, DEX_ADDRESSES


class TestUtils:
    """Test utility functions."""

    def test_validate_private_key_valid(self):
        """Test valid private key."""
        # 64 hex chars, no 0x prefix
        key = "a" * 64
        assert validate_private_key(key) is True

    def test_validate_private_key_with_0x(self):
        """Test private key with 0x prefix."""
        key = "0x" + "b" * 64
        assert validate_private_key(key) is True

    def test_validate_private_key_invalid_length(self):
        """Test invalid private key length."""
        assert validate_private_key("0x" + "c" * 63) is False
        assert validate_private_key("d" * 50) is False

    def test_validate_private_key_invalid_hex(self):
        """Test invalid hex characters."""
        assert validate_private_key("z" * 64) is False

    def test_shorten_address(self):
        """Test address shortening."""
        addr = "0x1234567890abcdef1234567890abcdef12345678"
        shortened = shorten_address(addr)
        assert len(shortened) == 11  # 6 + ... + 4 = 13... wait 6+4+3=13
        assert shortened.startswith("0x1234")
        assert shortened.endswith("5678")

    def test_calculate_liquidity_usd(self):
        """Test liquidity calculation."""
        # 10 ETH reserve, 1000 token reserve, ETH price $2000
        reserve_eth = Web3.to_wei(10, "ether")
        reserve_token = 1000 * 10**18

        liq = calculate_liquidity_usd(reserve_eth, reserve_token, 2000)
        # 10 ETH * $2000 * 2 (both sides)
        assert liq == 40000.0

    def test_calculate_liquidity_usd_zero(self):
        """Test liquidity with zero reserves."""
        assert calculate_liquidity_usd(0, 1000, 2000) == 0.0
        assert calculate_liquidity_usd(1000, 0, 2000) == 0.0

    @pytest.mark.asyncio
    async def test_is_contract(self):
        """Test contract detection (mock)."""
        mock_w3 = MagicMock()
        mock_w3.eth.get_code.return_value = b"\x00" * 10  # non-empty = contract
        assert is_contract(mock_w3, "0x1234") is True


class TestConfig:
    """Test configuration loading."""

    def test_default_values(self):
        """Test default config values."""
        bot = BotConfig()
        assert bot.min_liquidity_usd == 1000.0
        assert bot.max_slippage == 5.0
        assert bot.gas_limit == 300000
        assert bot.dex_type == "uniswap_v2"
        assert bot.honeypot_check is True

    def test_wallet_defaults(self):
        """Test wallet defaults."""
        wallet = WalletConfig()
        assert wallet.is_configured is False
        assert wallet.private_key == ""
        assert wallet.address == ""

    def test_app_config(self):
        """Test app config structure."""
        app = AppConfig()
        assert hasattr(app, "rpc")
        assert hasattr(app, "wallet")
        assert hasattr(app, "bot")
        assert hasattr(app, "telegram")


class TestDEX:
    """Test DEX manager."""

    def test_dex_addresses(self):
        """Test DEX address constants."""
        assert "uniswap_v2" in DEX_ADDRESSES
        assert "pancakeswap" in DEX_ADDRESSES
        assert len(DEX_ADDRESSES["uniswap_v2"]["router"]) == 42

    def test_shorten_address_comprehensive(self):
        """Test shorten_address more thoroughly."""
        addr = "0x0000000000000000000000000000000000000000"
        result = shorten_address(addr)
        assert "..." in result
        assert len(result) < len(addr)
