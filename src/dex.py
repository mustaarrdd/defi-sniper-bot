"""DEX interaction layer — Uniswap V2 style AMM."""

from web3 import Web3
from web3.types import TxParams, Wei
from typing import Optional
import logging

logger = logging.getLogger(__name__)

# Minimal ABI for a Uniswap V2 pair
PAIR_ABI = [
    {
        "constant": True,
        "inputs": [],
        "name": "getReserves",
        "outputs": [
            {"name": "_reserve0", "type": "uint112"},
            {"name": "_reserve1", "type": "uint112"},
            {"name": "_blockTimestampLast", "type": "uint32"},
        ],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "token0",
        "outputs": [{"name": "", "type": "address"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "token1",
        "outputs": [{"name": "", "type": "address"}],
        "type": "function",
    },
]

# Minimal ERC20 ABI
ERC20_ABI = [
    {
        "constant": True,
        "inputs": [],
        "name": "name",
        "outputs": [{"name": "", "type": "string"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "symbol",
        "outputs": [{"name": "", "type": "string"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "totalSupply",
        "outputs": [{"name": "", "type": "uint256"}],
        "type": "function",
    },
]

# Uniswap V2 Router ABI (for swap execution)
ROUTER_ABI = [
    {
        "inputs": [
            {"name": "amountOutMin", "type": "uint256"},
            {"name": "path", "type": "address[]"},
            {"name": "to", "type": "address"},
            {"name": "deadline", "type": "uint256"},
        ],
        "name": "swapExactETHForTokens",
        "outputs": [{"name": "amounts", "type": "uint256[]"}],
        "stateMutability": "payable",
        "type": "function",
    },
    {
        "inputs": [
            {"name": "amountIn", "type": "uint256"},
            {"name": "amountOutMin", "type": "uint256"},
            {"name": "path", "type": "address[]"},
            {"name": "to", "type": "address"},
            {"name": "deadline", "type": "uint256"},
        ],
        "name": "swapExactTokensForETH",
        "outputs": [{"name": "amounts", "type": "uint256[]"}],
        "stateMutability": "nonpayable",
        "type": "function",
    },
]

# Known DEX addresses
DEX_ADDRESSES = {
    "uniswap_v2": {
        "router": "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D",
        "factory": "0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f",
    },
    "pancakeswap": {
        "router": "0x10ED43C718714eb63d5aA57B78B54704E256024E",
        "factory": "0xcA143Ce32Fe78f1f7019d7d551a6402fC5350c73",
    },
    "sushiswap": {
        "router": "0xd9e1cE17f2641f24aE83637ab66a2cca9C378B9F",
        "factory": "0xC0AEe478e3658e2610c5F7A4A2E1777cE9e4f2Ac",
    },
}

FACTORY_ABI = [
    {
        "inputs": [{"name": "", "type": "address"}, {"name": "", "type": "address"}],
        "name": "getPair",
        "outputs": [{"name": "", "type": "address"}],
        "stateMutability": "view",
        "type": "function",
    },
]


class DEXManager:
    """Manages interactions with DEX contracts."""

    def __init__(self, w3: Web3, dex_type: str = "uniswap_v2"):
        self.w3 = w3
        self.dex_type = dex_type
        dex_info = DEX_ADDRESSES.get(dex_type, DEX_ADDRESSES["uniswap_v2"])

        self.router_address = Web3.to_checksum_address(dex_info["router"])
        self.factory_address = Web3.to_checksum_address(dex_info["factory"])

        self.router = w3.eth.contract(
            address=self.router_address, abi=ROUTER_ABI
        )
        self.factory = w3.eth.contract(
            address=self.factory_address, abi=FACTORY_ABI
        )

    def get_pair_address(self, token_a: str, token_b: str) -> Optional[str]:
        """Get the pair address for two tokens."""
        try:
            pair = self.factory.functions.getPair(
                Web3.to_checksum_address(token_a),
                Web3.to_checksum_address(token_b),
            ).call()
            return pair if pair != "0x0000000000000000000000000000000000000000" else None
        except Exception as e:
            logger.error(f"Error getting pair: {e}")
            return None

    def get_token_info(self, token_address: str) -> Optional[dict]:
        """Get basic token info (name, symbol, decimals)."""
        try:
            addr = Web3.to_checksum_address(token_address)
            token = self.w3.eth.contract(address=addr, abi=ERC20_ABI)
            return {
                "name": token.functions.name().call(),
                "symbol": token.functions.symbol().call(),
                "decimals": token.functions.decimals().call(),
            }
        except Exception as e:
            logger.warning(f"Failed to get token info for {token_address}: {e}")
            return None

    def estimate_buy(self, token_address: str, amount_eth: float) -> Optional[float]:
        """Estimate how many tokens you'd get for amount_eth."""
        try:
            WETH = Web3.to_checksum_address(
                "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
            )
            token = Web3.to_checksum_address(token_address)

            amounts = self.router.functions.getAmountsOut(
                self.w3.to_wei(amount_eth, "ether"),
                [WETH, token],
            ).call()

            token_contract = self.w3.eth.contract(
                address=token, abi=ERC20_ABI
            )
            decimals = token_contract.functions.decimals().call()
            return amounts[1] / (10**decimals)
        except Exception as e:
            logger.warning(f"Estimate failed: {e}")
            return None

    def build_swap_tx(
        self,
        token_address: str,
        amount_eth: float,
        slippage: float,
        from_address: str,
        deadline_minutes: int = 10,
    ) -> Optional[TxParams]:
        """Build a swap ETH → Token transaction."""
        try:
            WETH = Web3.to_checksum_address(
                "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
            )
            token = Web3.to_checksum_address(token_address)
            from_addr = Web3.to_checksum_address(from_address)

            # Get estimated amount out
            amounts = self.router.functions.getAmountsOut(
                self.w3.to_wei(amount_eth, "ether"),
                [WETH, token],
            ).call()

            amount_out_min = int(amounts[1] * (1 - slippage / 100))
            deadline = self.w3.eth.get_block("latest")["timestamp"] + (
                deadline_minutes * 60
            )

            return self.router.functions.swapExactETHForTokens(
                amount_out_min,
                [WETH, token],
                from_addr,
                deadline,
            ).build_transaction(
                {
                    "from": from_addr,
                    "value": self.w3.to_wei(amount_eth, "ether"),
                    "gas": 300000,
                    "nonce": self.w3.eth.get_transaction_count(from_addr),
                }
            )
        except Exception as e:
            logger.error(f"Failed to build swap tx: {e}")
            return None
