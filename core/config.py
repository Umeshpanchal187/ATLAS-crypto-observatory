import os
from dataclasses import dataclass
from pathlib import Path
from typing import List
from dotenv import load_dotenv

# Dynamically locate the project root directory (one level up from core/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"

# Explicitly load .env file from the absolute project root path
load_dotenv(dotenv_path=ENV_PATH)


@dataclass
class Config:
    api_key: str
    api_secret: str
    deribit_ws_url: str
    recording_path: str
    immutable_vault_path: str
    symbols: List[str]
    replay_speed: float
    log_level: str

    @classmethod
    def load(cls) -> "Config":
        """Loads configuration from environment variables with sensible defaults."""
        symbols_raw = os.getenv("APP_SYMBOLS", "BTC-PERPETUAL,ETH-PERPETUAL")

        return cls(
            api_key=os.getenv("API_KEY", "missing_key"),
            api_secret=os.getenv("API_SECRET", "missing_secret"),
            deribit_ws_url=os.getenv("DERIBIT_WS_URL", "wss://test.deribit.com/ws/api/v2"),
            recording_path=os.getenv("RECORDING_PATH", "data/raw"),
            immutable_vault_path=os.getenv("IMMUTABLE_VAULT_PATH", "data/vault"),
            symbols=[s.strip() for s in symbols_raw.split(",") if s.strip()],
            replay_speed=float(os.getenv("REPLAY_SPEED", "1.0")),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper()
        )


# Central settings singleton
settings = Config.load()