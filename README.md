# Gate.io 一目均衡表掃描與 Telegram 推播機器人

依 Gate.io 已收盤現貨 4 小時 K 線計算 Ichimoku 9/26/52 訊號，並透過 Telegram 推播突破雲帶起漲與跌破雲帶起跌 Top 10。

## 功能

- Gate.io 公開行情 API，不需要 API Key
- 流動性與交易對初篩（預設至少 1,000,000 USDT 24 小時成交額）
- 非同步抓取，併發限制與 `429`／`5xx` 指數退避重試
- 排除未收盤最後一根 K 線，避免未來函數
- Ichimoku 9/26/52 計算、雲帶平移、三役共振條件與多因子評分
- Telegram HTML 訊息格式、4096 字元限制分段及無訊號存活通知
- GitHub Actions 每 4 小時整點後第 3 分鐘執行，亦支援手動觸發

## 本地執行

```bash
python -m pip install -r requirements.txt
cp .env.example .env
# 填入 TELEGRAM_BOT_TOKEN 與 TELEGRAM_CHAT_ID
python -m src.main
```

本地可調整 `.env`：

- `INTERVAL`：預設 `4h`
- `MIN_QUOTE_VOLUME_USDT`：流動性門檻，預設 `1000000`
- `TOP_N`：每種方向最多推播筆數，預設 `10`
- `MARKET_TYPE`：目前支援 `spot` 或 `futures`

執行測試：

```bash
python -m pytest -q
python -m compileall -q src
```

## GitHub Actions

工作流程會在每 4 小時整點後第 3 分鐘執行，也支援手動觸發。請在 GitHub Repository Secrets 設定：

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

排程參數目前由 `.github/workflows/scan.yml` 的 `env` 固定，可直接修改該工作流程：

- `INTERVAL`
- `MIN_QUOTE_VOLUME_USDT`
- `TOP_N`

## 專案結構

```text
src/
├── config.py
├── gate_client.py
├── strategy.py
├── notifier.py
└── main.py
tests/
.github/workflows/scan.yml
```

## 免責聲明

本專案為量化指標自動篩選工具，不構成任何投資建議。
