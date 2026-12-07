"""Daily adjusted closes of ETFs standing in for cleared risk factors, read from the cache of the muninn study.

Nothing is fetched here: muninn/data.py wrote the cache (Yahoo, 2007 to 19 Nov 2026). Not redistributed.
"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("MARGIN_FLOOR_CACHE", os.path.join(HERE, "..", "muninn", "data"))
FACTORS = {"SPY": "US equities", "EFA": "equities ex US", "TLT": "long Treasuries", "IEF": "7 to 10 year Treasuries",
           "GLD": "gold", "USO": "oil", "FXE": "euro"}


def returns(symbol):
    with open(os.path.join(CACHE, symbol + ".json"), encoding="utf-8") as f:
        d = json.load(f)
    s = pd.Series(d["close"], index=pd.to_datetime(d["t"], unit="s").normalize(), dtype=float).dropna()
    s = s[~s.index.duplicated(keep="last")]
    return np.log(s).diff().dropna()
