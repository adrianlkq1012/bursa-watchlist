"""Backup data for the 8:30am and 5:15pm stock briefings, used when moomoo's sign-in has expired.

The briefings run in a cloud sandbox that can't reach Yahoo or Google News, so GitHub Actions
(.github/workflows/briefing-data.yml) runs this and publishes the result on the briefing-data branch.
Prices, volume and news for every watchlist stock, plus the last US session. No big-player flows:
only moomoo has those.

    python -m agent.briefing_data out.json
"""
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yfinance as yf

from . import news
from .data import fetch_prices

ROOT = Path(__file__).resolve().parent.parent
US = {"SPY": "S&P 500", "QQQ": "Nasdaq", "SOXX": "US chips", "NVDA": "Nvidia", "VRT": "Vertiv",
      "STX": "Seagate", "WDC": "Western Digital", "BZ=F": "Brent crude", "KC=F": "Coffee (arabica)",
      "MYR=X": "USD/MYR"}


def pct(now, before):
    return round((now / before - 1) * 100, 2)


def stock(s: dict) -> dict:
    df = fetch_prices(s["code"], "3mo").dropna(subset=["Close"])
    close, last20 = df["Close"], df.tail(20)
    normal = float(df["Volume"].iloc[-21:-1].median())
    volume = float(df["Volume"].iloc[-1])
    return {
        "last_session": str(df.index[-1].date()),
        "price": round(float(close.iloc[-1]), 4),
        "change_pct": pct(close.iloc[-1], close.iloc[-2]),
        "change_5d_pct": pct(close.iloc[-1], close.iloc[-6]),
        "change_20d_pct": pct(close.iloc[-1], close.iloc[-21]),
        "low_20d": round(float(last20["Low"].min()), 4),
        "high_20d": round(float(last20["High"].max()), 4),
        "volume": int(volume),
        "volume_vs_normal": round(volume / normal, 2) if normal else None,
        "recent_closes": {str(d.date()): round(float(c), 4) for d, c in close.tail(10).items()},
    }


def market(ticker: str) -> dict:
    close = yf.Ticker(ticker).history(period="1mo")["Close"].dropna()
    return {"last_session": str(close.index[-1].date()), "close": round(float(close.iloc[-1]), 4),
            "change_pct": pct(close.iloc[-1], close.iloc[-2])}


def attempt(fn, *args) -> dict:
    """One failing ticker mustn't lose the rest."""
    try:
        return fn(*args)
    except Exception as e:
        print(f"     {fn.__name__} failed for {args[0]}: {e}")
        return {"error": type(e).__name__}


def headlines(query, **kw):
    return [{k: n[k] for k in ("date", "title", "source")} for n in news.search(query, **kw)]


def main():
    request = ROOT / "ops" / "briefing-data"
    stocks = json.loads((ROOT / "watchlist.json").read_text())["stocks"]
    out = {
        "request": request.read_text().strip() if request.exists() else "",
        "at": datetime.now(ZoneInfo("Asia/Kuala_Lumpur")).strftime("%Y-%m-%d %H:%M"),
        "markets": {label: attempt(market, t) for t, label in US.items()},
        "market_news": headlines("Wall Street stocks", days=2, limit=6),
        "stocks": [{"code": s["code"], "short": s["short"], "name": s["name"], **attempt(stock, s),
                    "news": headlines(s["news_query"], days=30, limit=6, match=s.get("news_match"))}
                   for s in stocks],
    }
    if all("error" in s for s in out["stocks"]):
        sys.exit("No stock prices at all: not publishing")
    Path(sys.argv[1]).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
