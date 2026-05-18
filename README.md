# 🚀 DeFi Sniper Bot

Bot cerdas untuk **memonitor dan snipe token launches** di DEX (Uniswap V2/V3, PancakeSwap). Mendeteksi liquidity add otomatis dan execute buy dalam hitungan detik.

## ✨ Fitur

- ⚡ **Real-time monitoring** — Pantau pool baru di DEX favorit
- 🎯 **Auto-snipe** — Beli token otomatis pas liquidity pertama masuk
- 🔍 **Multi-DEX support** — Uniswap V2/V3, PancakeSwap, SushiSwap
- 🛡️ **Safety checks** — Honeypot detection, owner check, LP lock check
- 💰 **Take profit & Stop loss** — Auto-sell at target
- 📊 **Telegram notif** — Dapet update langsung di Telegram
- 🔐 **Environment based config** — Aman pake `.env`

## 📦 Tech Stack

- **Python 3.10+** — Core logic
- **Web3.py** — Blockchain interaction
- **asyncio** — Async event loop
- **python-dotenv** — Config management

## 🔧 Instalasi

```bash
# Clone repo
git clone https://github.com/joyner/defi-sniper-bot.git
cd defi-sniper-bot

# Install dependencies
pip install -r requirements.txt

# Setup config
cp .env.example .env
# Edit .env dengan wallet & RPC kamu
```

## ⚙️ Konfigurasi

Edit `.env`:

```env
# RPC
ETH_RPC_URL=https://eth-mainnet.g.alchemy.com/v2/YOUR_KEY
BSC_RPC_URL=https://bsc-dataseed.binance.org

# Wallet
PRIVATE_KEY=0xyour_private_key_here
WALLET_ADDRESS=0xyour_wallet_address

# Bot Settings
MIN_LIQUIDITY_USD=1000
MAX_SLIPPAGE=5.0
GAS_LIMIT=300000
GAS_PRICE_MULTIPLIER=1.2

# Telegram
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
```

## 🚀 Penggunaan

```bash
# Start monitoring
python src/monitor.py

# Run sniper (monitor + auto-buy)
python src/sniper.py --mode auto

# Test mode (no real tx)
python src/sniper.py --mode dry-run
```

## 🧪 Testing

```bash
pytest tests/ -v
```

## 📁 Struktur Project

```
defi-sniper-bot/
├── src/
│   ├── sniper.py        # Main bot logic
│   ├── monitor.py       # Pool/liq monitor
│   ├── utils.py         # Helper functions
│   └── dex.py           # DEX interactions
├── config/
│   ├── settings.py      # Config loader
│   └── tokens.json      # Token watchlist
├── tests/
│   └── test_sniper.py   # Unit tests
├── .env.example         # Env template
├── requirements.txt     # Dependencies
└── README.md            # This file
```

## ⚠️ Disclaimer

Bot ini untuk **educational purposes**. Crypto trading punya risiko tinggi. Gunakan dengan bijak dan hanya dengan dana yang kamu siap kehilangan.

## 📜 License

MIT

---
Dibuat dengan ❤️ sama [joyner](https://github.com/joyner)
