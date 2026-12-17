from typing import Iterable

import pandas as pd


def rolling_midpoint(series_high: pd.Series, series_low: pd.Series, window: int) -> pd.Series:
    return (series_high.rolling(window).max() + series_low.rolling(window).min()) / 2


def closed_candles(rows: list[list], market_type: str = "spot") -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=["timestamp", "high", "low", "close", "open"])

    if market_type == "spot":
        records = []
        for index, row in enumerate(rows):
            if len(row) < 6:
                continue
            if len(row) >= 8 and str(row[7]).lower() in ("false", "0"):
                continue
            if len(row) < 8 and index == len(rows) - 1:
                continue
            records.append({
                "timestamp": int(row[0]),
                "open": float(row[5]),
                "close": float(row[2]),
                "high": float(row[3]),
                "low": float(row[4]),
            })
    else:
        records = []
        for index, row in enumerate(rows):
            if len(row) < 6:
                continue
            if index == len(rows) - 1:
                continue
            records.append({
                "timestamp": int(row[0]),
                "open": float(row[5]),
                "close": float(row[2]),
                "high": float(row[3]),
                "low": float(row[4]),
            })

    frame = pd.DataFrame(records)
    if frame.empty:
        return frame
    frame = frame.sort_values("timestamp").drop_duplicates("timestamp", keep="last")
    return frame.reset_index(drop=True)


def ichimoku(frame: pd.DataFrame, tenkan: int = 9, kijun: int = 26, senkou_b: int = 52, displacement: int = 26) -> pd.DataFrame:
    df = frame.copy()
    df["tenkan"] = rolling_midpoint(df["high"], df["low"], tenkan)
    df["kijun"] = rolling_midpoint(df["high"], df["low"], kijun)
    df["span_a_raw"] = (df["tenkan"] + df["kijun"]) / 2
    df["span_b_raw"] = rolling_midpoint(df["high"], df["low"], senkou_b)
    df["span_a"] = df["span_a_raw"].shift(displacement)
    df["span_b"] = df["span_b_raw"].shift(displacement)
    df["kumo_top"] = df[["span_a", "span_b"]].max(axis=1)
    df["kumo_bot"] = df[["span_a", "span_b"]].min(axis=1)
    df["chikou_close_26"] = df["close"].shift(displacement)
    return df


def analyze_pair(pair: str, rows: list[list], market_type: str, tenkan: int, kijun: int, senkou_b: int, displacement: int) -> dict | None:
    frame = closed_candles(rows, market_type)
    if len(frame) < senkou_b + displacement + 2:
        return None
    df = ichimoku(frame, tenkan, kijun, senkou_b, displacement)
    if len(df) < 2:
        return None
    t = len(df) - 1
    p = t - 1
    close = float(df.iloc[t]["close"])
    prev_close = float(df.iloc[p]["close"])
    tenkan = float(df.iloc[t]["tenkan"])
    kijun = float(df.iloc[t]["kijun"])
    kumo_top = float(df.iloc[t]["kumo_top"])
    kumo_bot = float(df.iloc[t]["kumo_bot"])
    prev_top = float(df.iloc[p]["kumo_top"])
    prev_bot = float(df.iloc[p]["kumo_bot"])
    close_26 = float(df.iloc[t]["chikou_close_26"])
    span_a_raw = float(df.iloc[t]["span_a_raw"])
    span_b_raw = float(df.iloc[t]["span_b_raw"])

    bullish = close > kumo_top and prev_close <= prev_top and tenkan >= kijun and close > close_26
    bearish = close < kumo_bot and prev_close >= prev_bot and tenkan <= kijun and close < close_26
    if not bullish and not bearish:
        return None

    tk_strength = abs(tenkan - kijun) / close * 100
    if bullish:
        breakout_pct = (close - kumo_top) / close * 100
        future_bonus = 2.0 if span_a_raw > span_b_raw else 0.0
    else:
        breakout_pct = (kumo_bot - close) / close * 100
        future_bonus = 2.0 if span_a_raw < span_b_raw else 0.0
    score = future_bonus + tk_strength * 1.5 + breakout_pct * 2.0
    return {
        "pair": pair,
        "side": "bull" if bullish else "bear",
        "close": close,
        "score": score,
        "future_green": bullish and span_a_raw > span_b_raw,
        "future_red": bearish and span_a_raw < span_b_raw,
        "breakout_pct": breakout_pct,
    }
