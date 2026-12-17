import aiohttp


MAX_MESSAGE_LENGTH = 4096


def escape_html(value: object) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def format_price(value: float) -> str:
    if value >= 100:
        return f"${value:,.2f}"
    if value >= 1:
        return f"${value:,.3f}"
    return f"${value:.6g}"


def format_message(timestamp: str, interval: str, bullish: list[dict], bearish: list[dict]) -> str:
    lines = [
        "☁️ <b>Gate.io 一目均衡表雷達 (Ichimoku 9/26/52)</b>",
        f"⏰ 時間：{escape_html(timestamp)} | 週期：{escape_html(interval)}",
        "",
    ]
    lines.append("🚀 <b>突破雲帶起漲 Top 10</b>")
    if bullish:
        for i, item in enumerate(bullish, 1):
            future = "[未來綠雲]" if item["future_green"] else ""
            lines.append(
                f'{i}. <b>{escape_html(item["pair"])}</b> | {format_price(item["close"])} | '
                f'雲上 +{item["breakout_pct"]:.2f}% {future} [遲行突破]'
            )
    else:
        lines.append("本輪無符合一目均衡表共振突破之標的")

    lines.extend(["", "🔻 <b>跌破雲帶起跌 Top 10</b>"])
    if bearish:
        for i, item in enumerate(bearish, 1):
            future = "[未來紅雲]" if item["future_red"] else ""
            lines.append(
                f'{i}. <b>{escape_html(item["pair"])}</b> | {format_price(item["close"])} | '
                f'雲下 -{item["breakout_pct"]:.2f}% {future} [遲行跌破]'
            )
    else:
        lines.append("本輪無符合一目均衡表共振突破之標的")

    lines.extend(["", "⚠️ 免責聲明：本訊息為量化指標自動篩選結果，不構成任何投資建議。"])
    return "\n".join(lines)


def split_message(message: str, limit: int = MAX_MESSAGE_LENGTH) -> list[str]:
    if len(message) <= limit:
        return [message]
    chunks = []
    current = ""
    for line in message.splitlines() or [""]:
        if len(line) > limit:
            for start in range(0, len(line), limit):
                pieces = line[start:start + limit]
                if current:
                    chunks.append(current.rstrip())
                    current = ""
                chunks.append(pieces)
            continue
        if len(current) + len(line) + 1 > limit:
            if current:
                chunks.append(current.rstrip())
            current = line
        else:
            current = f"{current}\n{line}".lstrip("\n")
    if current:
        chunks.append(current)
    return chunks


async def send_telegram(token: str, chat_id: str, message: str) -> None:
    if not token or not chat_id:
        raise ValueError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are required")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    async with aiohttp.ClientSession() as session:
        for chunk in split_message(message):
            async with session.post(url, json={"chat_id": chat_id, "text": chunk, "parse_mode": "HTML", "disable_web_page_preview": True}) as response:
                if response.status >= 400:
                    text = await response.text()
                    raise RuntimeError(f"Telegram API error {response.status}: {text}")
