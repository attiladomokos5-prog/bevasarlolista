import hashlib
import html
import json
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

FEEDS = [
    ("streetkitchen.hu", "https://streetkitchen.hu/feed/"),
    ("mindmegette.hu", "https://www.mindmegette.hu/rss.xml"),
]

OUT_FILE = Path("receptek.json")


def fold_key(text: str) -> str:
    norm = unicodedata.normalize("NFD", text or "")
    stripped = "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", stripped.lower()).strip("-")


def strip_html(raw: str) -> str:
    unescaped = html.unescape(raw or "")
    no_tags = re.sub(r"<[^>]+>", " ", unescaped)
    return re.sub(r"\s+", " ", no_tags).strip()


def detect_category(title: str, body: str) -> tuple[str, str]:
    hay = f"{title} {body}".lower()
    if "leves" in hay:
        return "Leves", "🍲"
    if any(k in hay for k in ("gyors", "15 perc", "20 perc", "25 perc", "serpenyő")):
        return "Gyors", "⚡"
    return "Főétel", "🍽️"


def fetch_feed_recipes(site: str, url: str, limit: int = 40) -> list[dict]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; RecipeCatalogBot/1.0)",
            "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_bytes = resp.read()

    root = ET.fromstring(xml_bytes)
    items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
    out = []

    for item in items[:limit]:
        title = strip_html(
            item.findtext("title")
            or item.findtext("{http://www.w3.org/2005/Atom}title")
            or ""
        )
        link = (
            item.findtext("link")
            or (item.find("{http://www.w3.org/2005/Atom}link").attrib.get("href")
                if item.find("{http://www.w3.org/2005/Atom}link") is not None else "")
            or ""
        ).strip()
        desc = strip_html(
            item.findtext("description")
            or item.findtext("{http://www.w3.org/2005/Atom}summary")
            or ""
        )
        if not title or not link:
            continue

        category, icon = detect_category(title, desc)
        digest = hashlib.sha1(f"{site}:{link}".encode("utf-8")).hexdigest()[:10]
        out.append({
            "id": f"feed-{fold_key(title)[:28]}-{digest}",
            "title": title,
            "category": category,
            "tags": [category, "Magyaros"],
            "time": "40 perc",
            "servings": 4,
            "icon": icon,
            "sourceSite": site,
            "url": link,
            "ingredients": [],
            "steps": desc[:450] or "Részletek az eredeti receptoldalon.",
        })
    return out


def load_existing_recipes() -> list[dict]:
    if not OUT_FILE.exists():
        return []
    try:
        data = json.loads(OUT_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("recipes"), list):
            return data["recipes"]
    except Exception:
        pass
    return []


def main() -> None:
    collected = []
    ok_feeds = 0

    for site, url in FEEDS:
        try:
            rows = fetch_feed_recipes(site, url)
            collected.extend(rows)
            ok_feeds += 1
            print(f"[OK] {site}: {len(rows)} recept")
        except Exception as exc:
            print(f"[WARN] {site} kihagyva: {exc}")

    # Meglévő receptek megtartása fallbackként, ha valamelyik feed épp nem elérhető
    existing = load_existing_recipes()
    merged = []
    seen = set()
    for r in collected + existing:
        key = f"{r.get('sourceSite', '')}:{fold_key(r.get('title', ''))}"
        if not r.get("title") or key in seen:
            continue
        seen.add(key)
        merged.append(r)

    payload = {
        "source": f"GitHub Actions feed ({ok_feeds}/{len(FEEDS)} aktív)",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "recipes": merged,
    }
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Mentve: {OUT_FILE} ({len(merged)} egyedi recept)")


if __name__ == "__main__":
    main()
