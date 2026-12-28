"""Recent news headlines from Google News RSS (free, no key)."""
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

UA = {"User-Agent": "Mozilla/5.0"}


def _parse(xml: bytes, query: str):
    """News feeds occasionally return malformed XML; one bad feed mustn't stop the whole run."""
    try:
        return ET.fromstring(xml)
    except ET.ParseError as e:
        print(f"     bad news feed for {query}: {e} | starts {xml[:120]!r}")
        return None


def _mentions(title: str, name: str) -> bool:
    """Names with a word in capitals must match exactly: "VS Industry" isn't "P/E vs Industry"."""
    if any(w.isupper() for w in name.split()):
        return name in title
    return name.lower() in title.lower()


def search(query: str, days: int = 30, limit: int = 8, match: list = None) -> list:
    """match: if given, keep only headlines that mention one of these words."""
    q = urllib.parse.quote(f"{query} when:{days}d")
    url = f"https://news.google.com/rss/search?q={q}&hl=en-MY&gl=MY&ceid=MY:en"
    try:
        xml = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read()
    except Exception as e:
        print(f"     news fetch failed for {query}: {e}")
        return []
    root = _parse(xml, query)
    if root is None:
        return []

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    items, seen = [], set()
    for it in root.findall(".//item"):
        source = it.findtext("source") or ""
        title = it.findtext("title") or ""
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3]
        if match and not any(_mentions(title, m) for m in match):
            continue
        key = title.lower()[:60]
        if key in seen:
            continue
        seen.add(key)
        try:
            published = parsedate_to_datetime(it.findtext("pubDate"))
        except (TypeError, ValueError):
            continue
        if published < cutoff:
            continue
        items.append({
            "title": title,
            "source": source,
            "link": it.findtext("link"),
            "date": published.strftime("%Y-%m-%d"),
        })
    items.sort(key=lambda x: x["date"], reverse=True)
    return items[:limit]


def search_many(queries: list, days: int, limit: int) -> list:
    merged, seen = [], set()
    for q in queries:
        for item in search(q, days, limit):
            if item["title"] not in seen:
                seen.add(item["title"])
                merged.append(item)
    merged.sort(key=lambda x: x["date"], reverse=True)
    return merged[:limit]


def bing(query: str, days: int = 2, limit: int = 10):
    """Bing News RSS: like search() but each item also has a short summary paragraph,
    which tells the AI why something happened, not just that it did. None if Bing didn't
    return a feed (it sometimes serves a web page instead)."""
    url = "https://www.bing.com/news/search?" + urllib.parse.urlencode({"q": query, "format": "rss", "mkt": "en-us"})
    try:
        xml = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read()
    except Exception as e:
        print(f"     bing news failed for {query}: {e}")
        return None
    root = _parse(xml, query)
    if root is None:
        return None
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    items = []
    for it in root.findall(".//item"):
        try:
            published = parsedate_to_datetime(it.findtext("pubDate"))
        except (TypeError, ValueError):
            continue
        if published < cutoff:
            continue
        link = it.findtext("link") or ""
        # Bing wraps links in a click-tracker; the real address is its url= parameter
        link = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("url", [link])[0]
        source = next((el.text for el in it if el.tag.endswith("}Source")), "") or urllib.parse.urlparse(link).netloc
        items.append({
            "title": it.findtext("title") or "",
            "summary": (it.findtext("description") or "")[:300],
            "source": source,
            "link": link,
            "date": published.strftime("%Y-%m-%d"),
            "time": published,
        })
    return items[:limit]


def bing_many(queries: list, days: int, limit: int) -> list:
    """Newest first, one copy of each story across all queries."""
    merged, seen = [], set()
    for q in queries:
        items = bing(q, days)
        for item in search(q, days, 10) if items is None else items:
            key = item["title"].lower()[:60]
            if key not in seen:
                seen.add(key)
                merged.append(item)
    merged.sort(key=lambda x: str(x.get("time") or x["date"]), reverse=True)
    for item in merged:
        item.pop("time", None)
    return merged[:limit]
