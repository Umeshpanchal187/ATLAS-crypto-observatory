# ATLAS Crypto Observatory\nA historical market data pipeline for Deribit.


ATLAS Crypto Observatory 🚀

A high-performance, asynchronous, and deterministic cryptocurrency market data recorder, storage vault, and replay engine interfacing directly with the Deribit exchange WebSocket API.

Designed for quantitative trading infrastructure, ATLAS records raw market feeds in their native, untouched format, partitions them into an immutable Parquet-based time-series database, and plays them back with nanosecond-level ordering precision.

🏗️ System Architecture

The observatory is organized into a modular, clean-architecture directory structure:

atlas-crypto-observatory/
├── .env                         # Environment variables & secrets (ignored by Git)
├── .gitignore                   # Version control exclusions
├── main.py                      # Master Entry Point: Orchestrates Live Capture
├── core/
│   ├── config.py                # Module 7: Centralized configuration parsing
│   ├── logger.py                # Module 6: Structured JSON Log formatter
│   └── recorder.py              # Module 3: High-precision raw flight recorder (.jsonl)
├── connection/
│   └── deribit_ws.py            # Module 1 & 2: Asynchronous WebSocket API client
├── storage/
│   └── parquet_vault.py         # Module 4: Immutable daily Hive-style Parquet pipeline
└── replay/
    └── engine.py                # Module 5: Chronological, controllable replay engine


⚙️ Setup & Installation

Follow these steps to configure the observatory inside your PyCharm environment:

1. Prerequisites

Ensure you are using Python 3.12+. Open the PyCharm Terminal and install the required dependencies:

pip install websockets aiofiles pandas pyarrow python-dotenv


2. Configure Environment Settings

Create a .env file in your root folder (next to main.py) and supply your Deribit configurations:

# API Keys (Use Testnet by default, or provide your live keys)
API_KEY=your_deribit_client_id_here
API_SECRET=your_deribit_client_secret_here

# Connection Settings
DERIBIT_WS_URL=wss://test.deribit.com/ws/api/v2

# Storage Directories
RECORDING_PATH=data/raw
IMMUTABLE_VAULT_PATH=data/vault

# Active symbols to query and subscribe to (comma-separated)
APP_SYMBOLS=BTC-PERPETUAL,ETH-PERPETUAL

# Replay properties
REPLAY_SPEED=1.0
LOG_LEVEL=INFO


🚦 Operating Guide

The system supports three distinct modes of operation: Live Recording, Vault Storage Processing, and Deterministic Replays.

1. Stream & Record Live Market Feeds

To start recording raw, high-frequency tickers directly to disk, execute the main entry point:

python main.py


Lossless Storage: Subscriptions are auto-discovered (Spots, Futures, Options) and immediately written asynchronously to data/raw/deribit_ticks_YYYY-MM-DD.jsonl.

Zero Transformation: Raw JSON payloads are saved as-is alongside microsecond-accurate reception timestamps (recv_ts_ns).

2. Standardize & Partition to Parquet Vault

Once you have collected raw JSONL logs, they must be converted into high-performance, immutable column storage. This prevents file bloat over years of operations:

from storage.parquet_vault import ImmutableMarketStorage

vault = ImmutableMarketStorage()
vault.write_jsonl_to_parquet("data/raw/deribit_ticks_2026-07-09.jsonl")


Hive Partitioning Layout: Data is segmented into structural directories automatically:
data/vault/date=YYYY-MM-DD/instrument=SYMBOL/fragment.parquet

Optimal Space Savings: Columns are compressed using the highly-optimized ZSTD codec.

3. Chronological Stream Replay

To feed historical market conditions into backtesters, machine learning pipelines, or live trading dry-runs with precise event ordering:

import asyncio
from replay.engine import DeterministicReplayEngine

async def on_event(tick):
    print(f"Replayed tick: {tick['instrument']} @ {tick['last_price']}")

async def run_backtest():
    engine = DeterministicReplayEngine(callback=on_event)
    
    # Run, Pause, Adjust Speed, or Step Event-by-Event
    engine.set_speed(5.0)  # Replays 5 times faster than real life
    await engine.replay_partition(date_str="2026-07-09", instrument="BTC-PERPETUAL")

asyncio.run(run_backtest())


📊 Feature Verification Checklist

Module

Feature

Implementation Detail

Status

Module 1 & 2

Live API Connection

WebSocket handshake, live ticker auto-discovery, subscription chunking, and heartbeat verification.

✅

Module 3

Flight Recorder

Appends arrival telemetry (recv_ts_ns) asynchronously to raw JSON Lines safely.

✅

Module 4

Parquet Storage

Aggregates logs, formats types, and writes to unalterable Hive partitions by date and instrument.

✅

Module 5

Replay Engine

Chronological events streamed deterministically; supports pause, resume, steps, and speed-ups.

✅

Module 6

Structured Logging

Emits standard JSON logs directly to stdout for cloud-based system observation.

✅

Module 7

Configuration

Centralized, type-enforced system parameters handled via a unified .env controller.

✅

🔒 Security & Best Practices

Never commit .env or your real credentials to GitHub. Keep .env securely inside your .gitignore.

Clean up logs regularly: Raw .jsonl files consume disk space quickly. Run the Parquet pipeline to compress historical logs and safely clean up the raw data blocks.