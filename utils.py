import logging
import os
from dataclasses import dataclass
from typing import Optional

LOG_FILE = "logs/tradebot.log"

def setup_logging(verbose: bool = False) -> None:
    os.makedirs("logs", exist_ok=True)
    level = logging.DEBUG if verbose else logging.INFO
    formatter = logging.Formatter("%(asctime)s | %(name)s | %(levelname)s | %(message)s")

    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setLevel(level)
    fh.setFormatter(formatter)

    ch = logging.StreamHandler()
    ch.setLevel(level)
    ch.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers = [fh, ch]

@dataclass
class Config:
    api_key: str
    api_secret: str
    base_url: str = "https://testnet.binance.vision"  # Updated default; see reviewer comment in README/bot.py
    api_prefix: str = "/fapi/v1"  # Override to /api/v3 for Spot-only hosts
    leverage: Optional[int] = None
    is_isolated: Optional[bool] = None

def load_config_from_env() -> Config:
    api_key = os.getenv("BINANCE_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()
    base_url = os.getenv("BINANCE_BASE_URL", "https://testnet.binance.vision").strip()
    api_prefix = os.getenv("BINANCE_API_PREFIX", "/fapi/v1").strip()
    leverage = os.getenv("BINANCE_LEVERAGE", "").strip()
    is_isolated = os.getenv("BINANCE_IS_ISOLATED", "").strip().lower()

    lev_val = int(leverage) if leverage.isdigit() else None
    iso_val = None
    if is_isolated in {"true", "false"}:
        iso_val = is_isolated == "true"

    if not api_key or not api_secret:
        raise RuntimeError("Missing BINANCE_API_KEY or BINANCE_API_SECRET in environment.")

    return Config(api_key=api_key, api_secret=api_secret, base_url=base_url, api_prefix=api_prefix, leverage=lev_val, is_isolated=iso_val)

def validate_symbol(symbol: str) -> str:
    s = symbol.upper().strip()
    if not s.endswith("USDT"):
        raise ValueError("Symbol must end with USDT for USDT-M pairs (e.g., BTCUSDT).")
    return s

def validate_side(side: str) -> str:
    s = side.upper().strip()
    if s not in {"BUY", "SELL"}:
        raise ValueError("Side must be BUY or SELL.")
    return s

def positive_float(name: str, v: float) -> float:
    try:
        fv = float(v)
    except Exception:
        raise ValueError(f"{name} must be a number.")
    if fv <= 0:
        raise ValueError(f"{name} must be > 0.")
    return fv
