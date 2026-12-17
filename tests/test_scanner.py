from src.notifier import format_message, split_message
from src.strategy import closed_candles, ichimoku


def test_closed_candles_excludes_open_last_candle():
    rows = [
        [1, 100, 101, 102, 100, 101, 100, "true"],
        [2, 100, 102, 103, 101, 101, 100, "false"],
    ]
    df = closed_candles(rows)
    assert len(df) == 1
    assert df.iloc[0]["timestamp"] == 1


def test_ichimoku_displaces_cloud_lines():
    rows = []
    for i in range(120):
        high = 100 + i * 0.1
        low = 98 + i * 0.1
        rows.append([i, 100, 99 + i * 0.1, high, low, 99 + i * 0.1, 100, "true"])
    df = closed_candles(rows)
    result = ichimoku(df)
    assert result["span_a"].notna().sum() > 0
    assert result["span_b"].notna().sum() > 0
    assert "kumo_top" in result
    assert "kumo_bot" in result


def test_empty_message_and_splitting():
    message = format_message("2026-12-17 12:03 UTC+8", "4H", [], [])
    assert "本輪無符合一目均衡表共振突破之標的" in message
    assert len(split_message("x" * 5000)) >= 2
