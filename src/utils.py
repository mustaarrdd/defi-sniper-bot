"""Utility functions for DeFi Sniper Bot."""

import logging
from web3 import Web3
from typing import Optional


def setup_logger(name: str = "defi-sniper", level: int = logging.INFO) -> logging.Logger:
    """Configure and return a logger."""
    logger = logging.getLogger(name)
    logger.setLevel(level)

    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(message)s",
            datefmt="%H:%M:%S",
        )
    )
    if not logger.handlers:
        logger.addHandler(handler)

    return logger


def is_contract(w3: Web3, address: str) -> bool:
    """Check if an address is a contract."""
    try:
        code = w3.eth.get_code(Web3.to_checksum_address(address))
        return code != b""
    except Exception:
        return False


def calculate_liquidity_usd(
    reserve_eth: int, reserve_token: int, eth_price_usd: float
) -> float:
    """Calculate approximate liquidity in USD from pair reserves."""
    if reserve_eth == 0 or reserve_token == 0:
        return 0.0
    eth_reserve = Web3.from_wei(reserve_eth, "ether")
    return float(eth_reserve) * eth_price_usd * 2  # *2 for both sides


def shorten_address(address: str) -> str:
    """Shorten an address for display."""
    return f"{address[:6]}...{address[-4:]}"


def validate_private_key(key: str) -> bool:
    """Check if a private key looks valid."""
    key = key.replace("0x", "", 1) if key.startswith("0x") else key
    if len(key) != 64:
        return False
    try:
        int(key, 16)
        return True
    except ValueError:
        return False
