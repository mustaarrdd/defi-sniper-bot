#!/usr/bin/env python3
"""
DeFi Sniper Bot — Main entry point.

Monitors DEX for new token launches and executes automated buys.
"""

import asyncio
import argparse
from web3 import Web3
from typing import Optional

from config.settings import config
from src.monitor import PoolMonitor, NewPairEvent
from src.dex import DEXManager
from src.utils import (
    setup_logger,
    is_contract,
    validate_private_key,
    shorten_address,
)

logger = setup_logger("sniper")


class DeFiSniper:
    """Main sniper bot — monitors and buys new tokens."""

    def __init__(self, mode: str = "dry-run"):
        self.mode = mode
        self.w3: Optional[Web3] = None
        self.monitor: Optional[PoolMonitor] = None
        self.manager: Optional[DEXManager] = None
        self.bought_tokens: set = set()

    def setup(self) -> bool:
        """Initialize connections and validate config."""
        # Check RPC
        rpc_url = config.rpc.eth
        if not rpc_url:
            logger.error("❌ No ETH_RPC_URL configured!")
            return False

        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        if not self.w3.is_connected():
            logger.error(f"❌ Cannot connect to RPC: {rpc_url}")
            return False

        logger.info(f"✅ Connected — Chain ID: {self.w3.eth.chain_id}")

        # Check wallet
        if self.mode == "auto":
            if not config.wallet.is_configured:
                logger.error("❌ Wallet not configured (PRIVATE_KEY & WALLET_ADDRESS)")
                return False
            if not validate_private_key(config.wallet.private_key):
                logger.warning("⚠️ Private key looks invalid (wrong length?)")
            else:
                logger.info("✅ Private key validated")

            balance = self.w3.eth.get_balance(
                Web3.to_checksum_address(config.wallet.address)
            )
            balance_eth = float(Web3.from_wei(balance, "ether"))
            logger.info(
                f"💰 Balance: {balance_eth:.4f} ETH"
            )

            if balance_eth < config.bot.buy_amount_eth:
                logger.warning(
                    f"⚠️ Balance ({balance_eth:.4f} ETH) < buy amount "
                    f"({config.bot.buy_amount_eth} ETH)"
                )

        # Init DEX
        self.manager = DEXManager(self.w3, config.bot.dex_type)
        self.monitor = PoolMonitor(self.w3, config.bot.dex_type)

        if self.mode == "dry-run":
            logger.info("🧪 DRY RUN MODE — No real transactions will be executed")
        else:
            logger.info("⚡ LIVE MODE — Bot can execute transactions")

        return True

    async def on_new_token(self, event: NewPairEvent):
        """Handle a new token launch."""
        logger.info(
            f"🔥 {event.token_symbol} detected! "
            f"Liq: ${event.liquidity_usd:,.0f}"
        )

        if event.token_address.lower() in self.bought_tokens:
            return
        self.bought_tokens.add(event.token_address.lower())

        # Safety checks
        if not await self._safety_check(event.token_address):
            logger.warning(f"  ⛔ Safety check failed for {event.token_symbol}")
            return

        # Execute buy
        if self.mode == "auto":
            await self._execute_buy(event)

    async def _safety_check(self, token_address: str) -> bool:
        """Run safety checks on a token."""
        checks_passed = 0
        total_checks = 0

        # Check if address is a contract
        if config.bot.honeypot_check:
            total_checks += 1
            try:
                if is_contract(self.w3, token_address):
                    checks_passed += 1
                else:
                    logger.warning("  ⛔ Not a contract address!")
                    return False
            except Exception:
                logger.warning("  ⚠️ Contract check failed")

        # Check token info is readable
        if config.bot.owner_check:
            total_checks += 1
            info = self.manager.get_token_info(token_address)
            if info:
                logger.info(f"  ✅ Token: {info['symbol']} ({info['name']})")
                checks_passed += 1
            else:
                logger.warning("  ⛔ Cannot read token info — possible honeypot")
                return False

        logger.info(f"  ✅ Safety: {checks_passed}/{total_checks} checks passed")
        return True

    async def _execute_buy(self, event: NewPairEvent):
        """Execute a buy transaction."""
        try:
            buy_amount = config.bot.buy_amount_eth
            slippage = config.bot.max_slippage

            # Estimate
            estimated = self.manager.estimate_buy(event.token_address, buy_amount)
            if estimated:
                logger.info(
                    f"  📊 Est. receive: {estimated:.4f} {event.token_symbol}"
                )
            else:
                logger.warning("  ⚠️ Cannot estimate — proceeding anyway")

            # Build tx
            tx = self.manager.build_swap_tx(
                token_address=event.token_address,
                amount_eth=buy_amount,
                slippage=slippage,
                from_address=config.wallet.address,
            )

            if not tx:
                logger.error("  ❌ Failed to build transaction")
                return

            # Get gas price
            gas_price = self.w3.eth.gas_price
            tx["gasPrice"] = int(gas_price * config.bot.gas_price_multiplier)

            logger.info(
                f"  🚀 Sending buy tx...\n"
                f"     Amount: {buy_amount} ETH\n"
                f"     Gas: {config.bot.gas_limit:,} / {Web3.from_wei(tx['gasPrice'], 'gwei'):.1f} gwei\n"
                f"     Slippage: {slippage}%"
            )

            if self.mode == "dry-run":
                logger.info("  🧪 DRY RUN — tx ready, not sending")
                return

            # Sign & send
            signed_tx = self.w3.eth.account.sign_transaction(
                tx, config.wallet.private_key
            )
            tx_hash = self.w3.eth.send_raw_transaction(signed_tx.rawTransaction)

            logger.info(f"  ✅ TX SENT! Hash: {tx_hash.hex()}")
            logger.info(f"     Explorer: https://etherscan.io/tx/{tx_hash.hex()}")

            # Wait for receipt
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            if receipt["status"] == 1:
                logger.info(f"  ✅ BUY SUCCESS! Block: {receipt['blockNumber']}")
            else:
                logger.error("  ❌ TX FAILED!")

        except Exception as e:
            logger.error(f"  ❌ Buy execution error: {e}")

    async def run(self):
        """Start the sniper bot."""
        if not self.setup():
            return

        logger.info(f"🚀 DeFi Sniper Bot — Mode: {self.mode.upper()}")
        logger.info(f"   DEX: {config.bot.dex_type.upper()}")
        logger.info(f"   Buy amount: {config.bot.buy_amount_eth} ETH")
        logger.info(f"   Min liquidity: ${config.bot.min_liquidity_usd:,.0f}")
        logger.info(f"   Max slippage: {config.bot.max_slippage}%")

        try:
            await self.monitor.monitor_pairs(on_new_pair=self.on_new_token)
        except KeyboardInterrupt:
            logger.info("👋 Shutting down...")
            self.monitor.stop()


async def main():
    parser = argparse.ArgumentParser(
        description="DeFi Sniper Bot — Auto-buy new token launches",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python src/sniper.py --mode dry-run        # Test mode, no real tx
  python src/sniper.py --mode auto            # Live mode
  python src/sniper.py --mode auto --dex pancakeswap  # BSC
        """,
    )
    parser.add_argument(
        "--mode",
        choices=["auto", "dry-run"],
        default="dry-run",
        help="Operation mode (default: dry-run)",
    )
    parser.add_argument(
        "--dex",
        choices=["uniswap_v2", "pancakeswap", "sushiswap"],
        default=None,
        help="DEX to monitor (overrides .env)",
    )

    args = parser.parse_args()

    if args.dex:
        # Override dex type from config
        object.__setattr__(config.bot, "dex_type", args.dex)

    sniper = DeFiSniper(mode=args.mode)
    await sniper.run()


if __name__ == "__main__":
    asyncio.run(main())
