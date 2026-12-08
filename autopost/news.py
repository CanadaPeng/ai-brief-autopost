"""Collect recent AI news from RSS feeds and fetch article text / press images."""
import calendar
import re
import time
from urllib.parse import urljoin, urlparse

import feedparser
import requests
from bs4 import BeautifulSoup

from . import config


def _get(url, **kw):
    return requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=20, **kw)


def _clean(html, limit=400):
    text = BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text)[:limit]


def collect(seen_urls):
    """Return recent, not-yet-used articles from all feeds, newest first."""
    cutoff = time.time() - config.MAX_AGE_HOURS * 3600
    items = []
    for feed in config.FEEDS:
        try:
            resp = _get(feed["url"])
            resp.raise_for_status()
            parsed = feedparser.parse(resp.content)
        except Exception as e:  # one broken feed should not stop the run
            print(f"[news] skip {feed['name']}: {type(e).__name__}")
            continue
        for entry in parsed.entries[:15]:
            stamp = entry.get("published_parsed") or entry.get("updated_parsed")
            ts = calendar.timegm(stamp) if stamp else None
            link = entry.get("link")
            if not link or link in seen_urls or (ts and ts < cutoff):
                continue
            items.append({
                "source": feed["name"],
                "official": feed["official"],
                "title": _clean(entry.get("title"), 200),
                "summary": _clean(entry.get("summary")),
                "url": link,
                "ts": ts or 0,
            })
    items.sort(key=lambda x: x["ts"], reverse=True)
    print(f"[news] {len(items)} candidate articles")
    return items[:40]


def article(url):
    """Return (article text, image urls with og:image first, links to official pages)."""
    try:
        resp = _get(url)
        resp.raise_for_status()
    except Exception as e:
        print(f"[news] could not open article: {type(e).__name__}")
        return "", [], []
    soup = BeautifulSoup(resp.text, "html.parser")
    images = []
    for key in ("og:image", "twitter:image"):
        tag = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
        if tag and tag.get("content"):
            images.append(urljoin(url, tag["content"]))
            break
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
        tag.decompose()
    body = soup.find("article") or soup.find("main") or soup.body or soup
    for img in body.find_all("img"):
        src = img.get("src") or img.get("data-src") or ""
        if img.get("srcset"):
            src = img["srcset"].split(",")[-1].strip().split(" ")[0]  # largest candidate
        low = src.lower()
        if not src or low.startswith("data:") or any(w in low for w in ("logo", "icon", "avatar", ".svg", ".gif")):
            continue
        try:
            if int(img.get("width", "1000")) < 500:
                continue
        except ValueError:
            pass
        full = urljoin(url, src)
        if full not in images:
            images.append(full)
        if len(images) >= 5:
            break
    text = re.sub(r"\s+", " ", body.get_text(" ", strip=True))
    return text[:12000], images, official_links(body, url)


def is_official(url):
    host = urlparse(url).netloc.lower().removeprefix("www.")
    return any(host == d or host.endswith("." + d) for d in config.OFFICIAL_DOMAINS)


def official_links(body, base):
    """Links inside the article that point to a company's own announcement page."""
    out, domains = [], set()
    for a in body.find_all("a", href=True):
        domains.add(domain(urljoin(base, a["href"])))
        href = urljoin(base, a["href"]).split("#")[0]
        if is_official(href) and urlparse(href).path.strip("/") and href not in out:
            out.append(href)
    print(f"[news] official links: {len(out)}; linked sites: {sorted(d for d in domains if d)[:25]}")
    return out[:3]


def download_image(url):
    """Download an image and return bytes, or None."""
    try:
        resp = _get(url)
        resp.raise_for_status()
        if "image" not in resp.headers.get("Content-Type", "image"):
            return None
        return resp.content
    except Exception as e:
        print(f"[news] image download failed: {type(e).__name__}")
        return None


def domain(url):
    return urlparse(url).netloc.removeprefix("www.")
