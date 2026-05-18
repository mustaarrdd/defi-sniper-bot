#!/usr/bin/env python3
"""
Pool Monitor — watches for new liquidity pools on DEX and analyzes them.
"""

import asyncio
import time
from web3 import Web3
from typing import Optional, Callable, Coroutine, Any
from dataclasses import dataclass

from config.settings import config
from src.dex import DEXManager, DEX_ADDRESSES
from src.utils import setup_logger, calculate_liquidity_usd, is_contract, shorten_address

logger = setup_logger("monitor")


@dataclass
class NewPairEvent:
    token_address: str
    pair_address: str
    reserve_eth: int
    reserve_token: int
    token_symbol: str = "???"
    token_name: str = "???"
    liquidity_usd: float = 0.0
    timestamp: float = 0.0


class PoolMonitor:
    """Monitors DEX factories for new pair creation events."""

    def __init__(self, w3: Web3, dex_type: str = "uniswap_v2"):
        self.w3 = w3
        self.dex_type = dex_type
        self.manager = DEXManager(w3, dex_type)

        dex_info = DEX_ADDRESSES.get(dex_type, DEX_ADDRESSES["uniswap_v2"])
        factory_addr = Web3.to_checksum_address(dex_info["factory"])

        # Simplified PairCreated event signature
        self.pair_created_topic = Web3.keccak(
            text="PairCreated(address,address,address,uint256)"
        ).hex()

        self.factory_address = factory_addr
        self.seen_pairs: set = set()
        self._running = False
        self._stop_event = asyncio.Event()

    async def monitor_pairs(
        self,
        on_new_pair: Optional[Callable[[NewPairEvent], Coroutine[Any, Any, None]]] = None,
    ) -> None:
        """Continuously monitor for new pairs."""
        self._running = True
        logger.info(f"🔭 Monitoring {self.dex_type} factory: {shorten_address(self.factory_address)}")
        logger.info(f"   Poll interval: {config.bot.poll_interval}s")
        logger.info(f"   Min liquidity: ${config.bot.min_liquidity_usd:,.0f}")

        # Load existing pairs to avoid false positives
        self._load_existing_pairs()

        while self._running:
            try:
                await self._check_new_pairs(on_new_pair)
                await asyncio.sleep(config.bot.poll_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Monitor error: {e}")
                await asyncio.sleep(5)

        logger.info("🛑 Monitor stopped")

    def _load_existing_pairs(self):
        """Load known pairs so we don't re-trigger on them."""
        try:
            # Use PairCreated event logs from last 1000 blocks to seed
            latest = self.w3.eth.block_number
            from_block = max(latest - 1000, 0)

            logs = self.w3.eth.get_logs(
                {
                    "address": self.factory_address,
                    "topics": [self.pair_created_topic],
                    "fromBlock": hex(from_block),
                    "toBlock": hex(latest),
                }
            )

            for log in logs:
                pair_addr = "0x" + log["topics"][1].hex()[-40:]
                self.seen_pairs.add(pair_addr.lower())

            logger.info(f"   Loaded {len(self.seen_pairs)} existing pairs")
        except Exception as e:
            logger.warning(f"   Could not load existing pairs: {e}")

    async def _check_new_pairs(
        self,
        callback: Optional[Callable[[NewPairEvent], Coroutine[Any, Any, None]]],
    ):
        """Check for new pairs since last check."""
        latest = self.w3.eth.block_number
        latest_block = self.w3.eth.get_block(latest, full_transactions=True)

        # Check PairCreated events in latest block
        if latest_block and latest_block.get("transactions"):
            for tx in latest_block["transactions"]:
                if not isinstance(tx, dict):
                    continue
                tx_hash = tx.get("hash", b"")
                try:
                    receipt = self.w3.eth.get_transaction_receipt(tx_hash)
                except Exception:
                    continue

                if not receipt or not receipt.get("logs"):
                    continue

                for log in receipt["logs"]:
                    if log.get("address", "").lower() != self.factory_address.lower():
                        continue
                    if log.get("topics", [None])[0].hex() != self.pair_created_topic:
                        continue

                    # Parse the event
                    topics = log["topics"]
                    if len(topics) < 3:
                        continue

                    token0 = "0x" + topics[1].hex()[-40:]
                    token1 = "0x" + topics[2].hex()[-40:]
                    pair_addr = "0x" + log["data"][-40:]

                    if pair_addr.lower() in self.seen_pairs:
                        continue
                    self.seen_pairs.add(pair_addr.lower())

                    # Skip if already checked
                    event = await self._analyze_pair(token0, token1, pair_addr)
                    if event and callback:
                        asyncio.create_task(callback(event))

    async def _analyze_pair(
        self, token0: str, token1: str, pair_addr: str
    ) -> Optional[NewPairEvent]:
        """Analyze a newly discovered pair."""
        try:
            # WETH address
            WETH = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2".lower()

            if token0.lower() == WETH:
                token_address = token1
            elif token1.lower() == WETH:
                token_address = token0
            else:
                # Not a WETH pair, skip
                return None

            token_info = self.manager.get_token_info(token_address)
            if not token_info:
                return None

            pair_contract = self.w3.eth.contract(
                address=Web3.to_checksum_address(pair_addr),
                abi=[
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
                    }
                ],
            )
            reserves = pair_contract.functions.getReserves().call()

            reserve_eth = reserves[0] if token0.lower() == WETH else reserves[1]
            reserve_token = reserves[1] if token0.lower() == WETH else reserves[0]

            # Rough ETH price (simplified)
            eth_price = 3000  # fallback
            liq_usd = calculate_liquidity_usd(reserve_eth, reserve_token, eth_price)

            if liq_usd < config.bot.min_liquidity_usd:
                logger.debug(f"  ⏭ {token_info['symbol']} — liq too low (${liq_usd:.0f})")
                return None

            event = NewPairEvent(
                token_address=token_address,
                pair_address=pair_addr,
                reserve_eth=reserve_eth,
                reserve_token=reserve_token,
                token_symbol=token_info["symbol"],
                token_name=token_info["name"],
                liquidity_usd=liq_usd,
                timestamp=time.time(),
            )

            logger.info(
                f"  🎯 NEW PAIR: {event.token_symbol} ({event.token_name})\n"
                f"     Address: {shorten_address(event.token_address)}\n"
                f"     Liquidity: ${event.liquidity_usd:,.0f}\n"
                f"     Pair: {shorten_address(event.pair_address)}"
            )

            return event

        except Exception as e:
            logger.error(f"Error analyzing pair: {e}")
            return None

    def stop(self):
        """Stop the monitor."""
        self._running = False
        self._stop_event.set()


async def main():
    """Run monitor standalone."""
    w3 = Web3(Web3.HTTPProvider(config.rpc.eth))
    if not w3.is_connected():
        logger.error("❌ Cannot connect to Ethereum RPC")
        return

    logger.info(f"✅ Connected — Chain ID: {w3.eth.chain_id}")

    monitor = PoolMonitor(w3, config.bot.dex_type)

    try:
        await monitor.monitor_pairs()
    except KeyboardInterrupt:
        logger.info("👋 Shutting down...")
        monitor.stop()


if __name__ == "__main__":
    asyncio.run(main())
