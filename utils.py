# CAVA-UTILS — shared cache helpers used by all stage modules
import json
import os
import time
import pandas as pd
import yfinance as yf

from _config import config

CACHE_DIR = os.path.join(os.path.dirname(__file__), ".cache")
os.makedirs(CACHE_DIR, exist_ok=True)


def cache_path(key: str) -> str:
    return os.path.join(CACHE_DIR, key.replace("/", "_").replace(":", "_") + ".json")


def cache_read(key: str):
    path = cache_path(key)
    if not os.path.exists(path):
        return None
    if time.time() - os.path.getmtime(path) > config.CACHE_TTL_SECONDS:
        return None
    with open(path) as f:
        return json.load(f)


def cache_write(key: str, data):
    with open(cache_path(key), "w") as f:
        json.dump(data, f)


def fetch_ohlcv(ticker: str, period: str, interval: str) -> pd.DataFrame:
    """Fetch OHLCV via yfinance with 1-hour local cache."""
    key = f"ohlcv_{ticker}_{period}_{interval}"
    cached = cache_read(key)
    if cached:
        df = pd.DataFrame(cached)
        df.index = pd.to_datetime(df.index)
        df.columns = df.columns.astype(str)
        return df
    df = yf.download(ticker, period=period, interval=interval,
                     progress=False, auto_adjust=True)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    serializable = {str(col): {str(k): v for k, v in df[col].items()}
                    for col in df.columns}
    cache_write(key, serializable)
    return df


def clear_cache(ticker: str = None):
    """Clear cache files, optionally filtered to a specific ticker."""
    for f in os.listdir(CACHE_DIR):
        if ticker is None or ticker in f or f.startswith("vix") or f.startswith("pcr"):
            os.remove(os.path.join(CACHE_DIR, f))
