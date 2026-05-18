"""Configuration loader for DeFi Sniper Bot."""

import os
from dotenv import load_dotenv
from dataclasses import dataclass, field
from typing import Optional

load_dotenv()


@dataclass
class RPCConfig:
    eth: str = field(default_factory=lambda: os.getenv("ETH_RPC_URL", ""))
    bsc: str = field(default_factory=lambda: os.getenv("BSC_RPC_URL", ""))
    polygon: str = field(default_factory=lambda: os.getenv("POLYGON_RPC_URL", ""))


@dataclass
class WalletConfig:
    private_key: str = field(default_factory=lambda: os.getenv("PRIVATE_KEY", ""))
    address: str = field(default_factory=lambda: os.getenv("WALLET_ADDRESS", ""))

    @property
    def is_configured(self) -> bool:
        return bool(self.private_key and self.address)


@dataclass
class BotConfig:
    min_liquidity_usd: float = float(os.getenv("MIN_LIQUIDITY_USD", "1000"))
    max_slippage: float = float(os.getenv("MAX_SLIPPAGE", "5.0"))
    gas_limit: int = int(os.getenv("GAS_LIMIT", "300000"))
    gas_price_multiplier: float = float(os.getenv("GAS_PRICE_MULTIPLIER", "1.2"))
    buy_amount_eth: float = float(os.getenv("BUY_AMOUNT_ETH", "0.01"))
    take_profit_pct: float = float(os.getenv("TAKE_PROFIT_PERCENT", "50"))
    stop_loss_pct: float = float(os.getenv("STOP_LOSS_PERCENT", "20"))
    poll_interval: int = int(os.getenv("POLL_INTERVAL_SECONDS", "2"))
    dex_type: str = os.getenv("DEX_TYPE", "uniswap_v2")

    # Safety checks
    honeypot_check: bool = os.getenv("HONEYPOT_CHECK", "true").lower() == "true"
    owner_check: bool = os.getenv("OWNER_CHECK", "true").lower() == "true"
    lp_lock_check: bool = os.getenv("LP_LOCK_CHECK", "true").lower() == "true"


@dataclass
class TelegramConfig:
    bot_token: Optional[str] = os.getenv("TELEGRAM_BOT_TOKEN") or None
    chat_id: Optional[str] = os.getenv("TELEGRAM_CHAT_ID") or None

    @property
    def enabled(self) -> bool:
        return bool(self.bot_token and self.chat_id)


@dataclass
class AppConfig:
    rpc: RPCConfig = field(default_factory=RPCConfig)
    wallet: WalletConfig = field(default_factory=WalletConfig)
    bot: BotConfig = field(default_factory=BotConfig)
    telegram: TelegramConfig = field(default_factory=TelegramConfig)


# Singleton
config = AppConfig()
