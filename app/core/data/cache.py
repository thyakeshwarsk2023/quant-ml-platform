import logging
import os
import re
from pathlib import Path
import pandas as pd
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

CACHE_DIR = "data_cache"
_SAFE_SYMBOL_RE = re.compile(r"[^A-Za-z0-9.\^_-]+")


# =========================
# PATH
# =========================
def _sanitize_symbol(symbol: str) -> str:
    """Strip path separators and unsafe characters from cache symbol names."""
    cleaned = os.path.basename(str(symbol or "").strip())
    cleaned = cleaned.replace("..", "")
    cleaned = _SAFE_SYMBOL_RE.sub("_", cleaned).strip("._")
    if not cleaned:
        raise ValueError("Invalid cache symbol")
    return cleaned


def get_cache_path(symbol):
    safe_symbol = _sanitize_symbol(symbol)
    cache_root = Path(CACHE_DIR).resolve()
    target = (cache_root / f"{safe_symbol}.csv").resolve()
    if not target.is_relative_to(cache_root):
        raise ValueError(f"Unsafe cache path for symbol: {symbol}")
    return str(target)


# =========================
# CACHE VALIDITY
# =========================
def is_cache_valid(path, expiry_days):
    if not os.path.exists(path):
        return False

    file_time = datetime.fromtimestamp(os.path.getmtime(path))
    return datetime.now() - file_time < timedelta(days=expiry_days)


# =========================
# LOAD CACHE
# =========================
def load_from_cache(symbol, expiry_days=1):
    path = get_cache_path(symbol)

    if os.path.exists(path) and is_cache_valid(path, expiry_days):
        logger.info(f"Using fresh cache for {symbol}")

        try:
            df = pd.read_csv(path, index_col=0, parse_dates=True)

            # =========================
            # FORCE NUMERIC
            # =========================
            for col in ["Open", "High", "Low", "Close", "Volume"]:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce")

            # =========================
            # CLEAN BAD DATA
            # =========================
            df = df.replace([float("inf"), -float("inf")], pd.NA)
            df = df.dropna()

            # MINIMUM LENGTH CHECK
            if len(df) < 50:
                logger.warning(f"Cache too small for {symbol}, ignoring")
                return None

            return df

        except Exception as e:
            logger.warning(f"Corrupted cache for {symbol}: {e}")
            return None

    return None


# =========================
# SAVE CACHE
# =========================
def save_to_cache(symbol, data):
    os.makedirs(CACHE_DIR, exist_ok=True)

    path = get_cache_path(symbol)

    # Ensure index is datetime
    if not isinstance(data.index, pd.DatetimeIndex):
        data.index = pd.to_datetime(data.index, errors="coerce")

    data.to_csv(path)
    logger.info(f"Saved {symbol} to cache")


# =========================
# CLEAR CACHE
# =========================
def clear_cache(symbol):
    path = get_cache_path(symbol)

    if os.path.exists(path):
        os.remove(path)
        logger.info(f"Cache cleared for {symbol}")


# =========================
# CLEAR ALL CACHE
# =========================
def clear_all_cache():
    if not os.path.exists(CACHE_DIR):
        return

    for file in os.listdir(CACHE_DIR):
        path = os.path.join(CACHE_DIR, file)
        try:
            os.remove(path)
        except Exception:
            pass

    logger.info("Cleared entire cache")