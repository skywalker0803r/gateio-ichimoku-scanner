# Gate.io 一目均衡表（Ichimoku Cloud）自動掃描與 Telegram 推播機器人 - 開發藍圖計畫書

> **文件目標**：本藍圖提供完整、可直接落地的技術規格與施工步驟。將本文件放入 **`gateio-ichimoku-scanner`** 專案的 GitHub Codespaces 後，開發者或 AI 輔助工具可嚴格按照本藍圖建立專案、完成開發、進行本地驗證，並透過 GitHub Actions 實現每 4 小時全自動掃描與 Telegram 推播。

## 1. 系統架構與核心目標

### 1.1 專案定位與互補性

* **策略核心**：日系全方位共振系統 **一目均衡表（Ichimoku Kinko Hyo, 參數 `9 / 26 / 52 / 26`）**。
* **互補價值**：同時要求「價格突破雲帶、轉換線／基準線排列、遲行帶無阻力」多方共振，訊號雜訊極少，與 **`gateio-vegas-scanner`（維加斯通道）**、**`gateio-ttm-squeeze-scanner`（TTM Squeeze）** 及 **`gateio-donchian-scanner`（海龜突破）** 形成完整的高確定性濾網。
* **全自動排程**：利用免費的 **GitHub Actions** 每 4 小時（K 線收盤後）自動觸發執行。
* **即時推播**：推播至獨立的 Telegram Bot（`TELEGRAM_BOT_TOKEN` 與 `TELEGRAM_CHAT_ID`），每次篩選出 **「突破雲帶起漲（Top 10）」** 與 **「跌破雲帶起跌（Top 10）」** 代幣。

### 1.2 技術棧（Tech Stack）

* **語言**：Python 3.11+
* **非同步網路請求**：`aiohttp` + `asyncio`（搭配 `Semaphore` 控制併發與速率限制）
* **資料處理與指標計算**：`pandas` + `numpy`（純 Python/NumPy 實作，不依賴 TA-Lib）
* **排程與部署**：GitHub Actions (`.github/workflows/scan.yml`)
* **通知管道**：Telegram Bot API (`POST https://api.telegram.org/bot<TOKEN>/sendMessage`)

## 2. 專案目錄結構

請在專案根目錄建立以下結構：

```text
gateio-ichimoku-scanner/
├── .github/
│   └── workflows/
│       └── scan.yml              # GitHub Actions 排程與手動觸發設定
├── src/
│   ├── __init__.py
│   ├── config.py                 # 參數集中管理 (週期、限速、濾網門檻)
│   ├── gate_client.py            # Gate.io API v4 非同步抓取與重試機制
│   ├── strategy.py               # 一目均衡表五線計算、共振條件與評分邏輯
│   ├── notifier.py               # Telegram 訊息排版與推播 (含防超長分段)
│   └── main.py                   # 主程式進入點 (編排抓取 -> 計算 -> 排序 -> 推播)
├── requirements.txt              # aiohttp, pandas, numpy, python-dotenv
├── .env.example                  # 本地測試環境變數範本
├── .gitignore                    # 排除 .env, __pycache__ 等
└── README.md
```

## 3. Gate.io API v4 串接與限速規格

### 3.1 Base URL 與公開端點（免 API Key）

本專案僅讀取公開行情，**不需要**申請 Gate.io API Key。

* **Base URL**：`https://api.gateio.ws/api/v4`

#### 步驟 A：取得所有交易對與 24h 成交額（流動性初篩）

* **端點**：`GET /spot/tickers`（現貨）或 `GET /futures/usdt/tickers`（合約，可透過 `config.py` 切換）
* **過濾規則**：
  1. 僅保留以 `_USDT` 結尾的交易對。
  2. 排除穩定幣對（`USDC_USDT`, `FDUSD_USDT`, `DAI_USDT`, `TUSD_USDT`, `USDE_USDT` 等）及槓桿代幣（含 `3L`, `3S`, `5L`, `5S`）。
  3. **流動性門檻**：僅保留 24h 成交額 `quote_volume >= MIN_QUOTE_VOLUME_USDT`（預設 `1000000` USDT，可調整）之交易對。

#### 步驟 B：批量抓取 K 線資料

* **端點**：`GET /spot/candlesticks`
* **查詢參數**：
  * `currency_pair`：例如 `BTC_USDT`
  * `interval`：預設 `4h`（配合每 4 小時排程；也可透過環境變數切換為 `1h`）
  * `limit`：`150`（先行帶 B 需要 52 根加上向右平移 26 根，最少需 78 根，拉 150 根確保完整收斂）
* **回傳格式**：`[timestamp, quote_volume, close, high, low, open, base_volume, is_closed]`
* **防未來函數（CRITICAL）**：
  * 務必剔除尚未收盤的最後一根 K 線（`is_closed == "false"`），統一使用最新一根已收盤的 K 線（`t`）進行訊號判定。

### 3.2 非同步併發與限速設計

* 使用 `asyncio.Semaphore(15)` 控制最大同時連線數。
* 遇到 HTTP `429 Too Many Requests` 或 `5xx` 時實作指數退避重試（Exponential Backoff），最多重試 3 次。

## 4. 核心量化邏輯與評分公式

### 4.1 五線指標定義（經典參數 `9 / 26 / 52 / 26`）

全部基於已收盤 K 線的 `high`, `low`, `close` 計算：

1. **轉換線（Tenkan-sen）**：
   $$\text{Tenkan}_t = \frac{\max(\text{high}, 9) + \min(\text{low}, 9)}{2}$$
2. **基準線（Kijun-sen）**：
   $$\text{Kijun}_t = \frac{\max(\text{high}, 26) + \min(\text{low}, 26)}{2}$$
3. **先行帶 A（Senkou Span A，向右平移 26 根）**：
   $$\text{SpanA\_raw}_t = \frac{\text{Tenkan}_t + \text{Kijun}_t}{2}, \quad \text{SpanA}_t = \text{SpanA\_raw}_{t-26}$$
4. **先行帶 B（Senkou Span B，向右平移 26 根）**：
   $$\text{SpanB\_raw}_t = \frac{\max(\text{high}, 52) + \min(\text{low}, 52)}{2}, \quad \text{SpanB}_t = \text{SpanB\_raw}_{t-26}$$
5. **當前雲帶上下緣（Kumo）**：
   * `kumo_top[t]` = $\max(\text{SpanA}_t, \text{SpanB}_t)$
   * `kumo_bot[t]` = $\min(\text{SpanA}_t, \text{SpanB}_t)$
6. **遲行帶（Chikou Span）**：當根收盤價 `close[t]` 與 26 根前收盤價 `close[t-26]` 比較（嚴禁偷看未來）。

### 4.2 進場觸發條件（剛突破雲帶第一根）

#### 🟢 多頭起漲訊號（Bullish Breakout / 三役好轉）

1. **價格突破雲帶**：`close[t] > kumo_top[t]` **且** `close[t-1] <= kumo_top[t-1]`（剛收出雲上第一根）
2. **轉換線在基準線之上**：`Tenkan[t] >= Kijun[t]`（短期動能強於中期）
3. **遲行帶無阻力**：`close[t] > close[t - 26]`（確認突破有效）

#### 🔴 空頭起跌訊號（Bearish Breakdown / 三役逆轉）

1. **價格跌破雲帶**：`close[t] < kumo_bot[t]` **且** `close[t-1] >= kumo_bot[t-1]`（剛收出雲下第一根）
2. **轉換線在基準線之下**：`Tenkan[t] <= Kijun[t]`
3. **遲行帶無支撐**：`close[t] < close[t - 26]`

### 4.3 多因子排序評分公式（Score — 選出 Top 10）

* **未來雲帶方向（`future_kumo_bonus`）**：
  * 多頭若 `SpanA_raw[t] > SpanB_raw[t]`（未來轉綠雲）加 `+2.0` 分。
  * 空頭若 `SpanA_raw[t] < SpanB_raw[t]`（未來轉紅雲）加 `+2.0` 分。
* **轉換／基準乖離動能（`tk_strength`）**：
  $$\text{tk\_strength} = \frac{|\text{Tenkan}_t - \text{Kijun}_t|}{\text{close}_t} \times 100$$
* **突破雲帶乾淨度（`breakout_pct`）**：
  * 多頭：$\frac{\text{close}_t - \text{kumo\_top}_t}{\text{close}_t} \times 100$
  * 空頭：$\frac{\text{kumo\_bot}_t - \text{close}_t}{\text{close}_t} \times 100$
* **綜合分數**：
  $$\text{Score} = \text{future\_kumo\_bonus} + (\text{tk\_strength} \times 1.5) + (\text{breakout\_pct} \times 2.0)$$

## 5. Telegram 推播訊息格式 (`notifier.py`)

使用 HTML `parse_mode`，格式簡潔、方便手機一眼掃描（並注意單則訊息 4096 字元上限，必要時分段發送）：

```html
☁️ <b>Gate.io 一目均衡表雷達 (Ichimoku 9/26/52)</b>
⏰ 時間：2026-12-17 12:03 UTC+8 | 週期：4H

🚀 <b>突破雲帶起漲 Top 10</b>
1. <b>BTC_USDT</b> | $105,200 | 雲上 +0.8% | [未來綠雲] | [遲行突破]
...

🔻 <b>跌破雲帶起跌 Top 10</b>
1. <b>XYZ_USDT</b> | $1.234 | 雲下 -1.1% | [未來紅雲] | [遲行跌破]
...

⚠️ 免責聲明：本訊息為量化指標自動篩選結果，不構成任何投資建議。
```

*(若無符合條件之幣種，亦回報「本輪無符合一目均衡表共振突破之標的」，確認系統正常存活。)*

## 6. GitHub Actions 自動化排程設定 (`.github/workflows/scan.yml`)

```yaml
name: Gate.io Ichimoku Cloud Scanner

on:
  schedule:
    # 每 4 小時整點後第 3 分鐘執行 (確保 K 線收盤，並與其他策略錯開)
    - cron: '3 */4 * * *'
  workflow_dispatch: # 支援手動點擊立即測試

jobs:
  scan-and-notify:
    runs-on: ubuntu-latest
    timeout-minutes: 10

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
          cache: 'pip'

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt

      - name: Run Ichimoku Scanner
        env:
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
          INTERVAL: "4h"
          MIN_QUOTE_VOLUME_USDT: "1000000"
          TOP_N: "10"
        run: python -m src.main
```

## 7. `requirements.txt` 清單

```text
aiohttp>=3.9.0
pandas>=2.1.0
numpy>=1.26.0
python-dotenv>=1.0.0
```

## 8. Codespaces 按圖施工步驟（Checklist）

1. **建立檔案**：依照第 2 節目錄結構建立所有檔案與 `requirements.txt`。
2. **實作 `src/config.py`**：讀取環境變數與策略預設參數（`TENKAN=9`, `KIJUN=26`, `SENKOU_B=52`, `DISPLACEMENT=26`, `INTERVAL="4h"`, `TOP_N=10`）。
3. **實作 `src/gate_client.py`**：使用 `aiohttp` 抓取 `/spot/tickers` 與 `/spot/candlesticks`（`limit=150`），內建 `Semaphore(15)` 與 `429` 指數退避重試。
4. **實作 `src/strategy.py`**：實作一目均衡表五線計算（含平移 26 根）、三役好轉／逆轉判定與多因子評分排序。
5. **實作 `src/notifier.py`**：格式化 HTML 訊息並發送至 Telegram Bot API。
6. **實作 `src/main.py`**：串接完整流程並加上 `logging`。
7. **本地驗證**：在 Codespaces 設定 `.env` 後執行 `python -m src.main`，確認手機順利收到推播。
8. **上線部署**：Push 至 GitHub，於 **Settings → Secrets and variables → Actions → Repository secrets** 填入 `TELEGRAM_BOT_TOKEN` 與 `TELEGRAM_CHAT_ID`，至 **Actions** 頁面手動觸發 **Run workflow** 完成首次雲端驗證。