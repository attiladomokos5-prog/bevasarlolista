import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "hu-HU,hu;q=0.9,en;q=0.8",
}

SOURCES = [
    ("streetkitchen.hu", "https://streetkitchen.hu/sitemap_index.xml"),
    ("mindmegette.hu", "https://www.mindmegette.hu/sitemap.xml"),
    ("nosalty.hu", "https://nosalty.hu/sitemap.xml"),
]

MAX_PER_SITE = 40  # több recept -> jobb találati arány
TIMEOUT = 20


def stable_id(url: str) -> str:
    return "gh-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


def fetch_text(url: str) -> str | None:
    try:
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        if r.status_code == 200 and r.text:
            return r.text
    except requests.RequestException:
        return None
    return None


def extract_sitemap_recipe_urls(sitemap_url: str, domain: str, limit: int) -> list[str]:
    xml_text = fetch_text(sitemap_url)
    if not xml_text:
        return []

    urls: list[str] = []
    sub_sitemaps: list[str] = []

    try:
        root = ET.fromstring(xml_text)
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

        for loc in root.findall(".//sm:sitemap/sm:loc", ns):
            if loc.text:
                s_url = loc.text.strip()
                low = s_url.lower()
                if any(k in low for k in ("recipe", "recept", "post", "article", "cikk")):
                    sub_sitemaps.append(s_url)

        for loc in root.findall(".//sm:url/sm:loc", ns):
            if loc.text:
                u = loc.text.strip()
                if domain in u and not any(
                    bad in u.lower()
                    for bad in ("/kategoria/", "/tag/", "/cimke/", "/szerzo/", "/galeria/", "/video/")
                ):
                    urls.append(u)
    except ET.ParseError:
        urls = re.findall(rf"https?://[^\s<>\"]*{re.escape(domain)}[^\s<>\"]*", xml_text)

    for sub in sub_sitemaps[:5]:
        if len(urls) >= limit * 4:
            break
        sub_xml = fetch_text(sub)
        if not sub_xml:
            continue
        found = re.findall(r"<loc>\s*(https?://[^<]+)\s*</loc>", sub_xml)
        for u in found:
            if domain in u and u not in urls:
                urls.append(u)
                if len(urls) >= limit * 4:
                    break

    seen: set[str] = set()
    out: list[str] = []
    for u in urls:
        clean = u.split("#")[0].strip()
        if clean not in seen:
            seen.add(clean)
            out.append(clean)
    return out[: limit * 4]
