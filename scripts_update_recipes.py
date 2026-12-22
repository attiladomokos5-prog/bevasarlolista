import json
import re
import time
import urllib.parse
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

MAX_PER_SITE = 15
TIMEOUT = 20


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
            if loc.text and ("recipe" in loc.text.lower() or "recept" in loc.text.lower() or "post" in loc.text.lower()):
                sub_sitemaps.append(loc.text.strip())
        for loc in root.findall(".//sm:url/sm:loc", ns):
            if loc.text:
                u = loc.text.strip()
                if domain in u and any(k in u.lower() for k in ("recept", "recipe", "etel", "fozes")):
                    urls.append(u)
    except ET.ParseError:
        urls = re.findall(rf"https?://[^\s<>"]*{re.escape(domain)}[^\s<>"]*", xml_text)

    for sub in sub_sitemaps[:3]:
        if len(urls) >= limit * 2:
            break
        sub_xml = fetch_text(sub)
        if not sub_xml:
            continue
        found = re.findall(r"<loc>\s*(https?://[^<]+)\s*</loc>", sub_xml)
        for u in found:
            if domain in u and u not in urls:
                urls.append(u)
                if len(urls) >= limit * 2:
                    break

    # Deduplicate preserving order
    seen: set[str] = set()
    out: list[str] = []
    for u in urls:
        clean = u.split("#")[0].strip()
        if clean not in seen:
            seen.add(clean)
            out.append(clean)
    return out[: limit * 2]


def find_json_ld_recipes(obj: Any) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    if isinstance(obj, dict):
        t = obj.get("@type")
        types = t if isinstance(t, list) else [t]
        if any(isinstance(x, str) and x.lower() == "recipe" for x in types):
            results.append(obj)
        for v in obj.values():
            results.extend(find_json_ld_recipes(v))
    elif isinstance(obj, list):
        for item in obj:
            results.extend(find_json_ld_recipes(item))
    return results


def parse_ingredient_line(line: str) -> dict[str, Any]:
    s = re.sub(r"\s+", " ", line.strip())
    m = re.match(
        r"^(\d+(?:[.,]\d+)?)\s*(kg|g|dkg|l|dl|ml|db|ek|tk|csomag)?\s*(?:of\s+)?(.+)$",
        s,
        flags=re.IGNORECASE,
    )
    if m:
        qty = float(m.group(1).replace(",", "."))
        unit = (m.group(2) or "db").lower()
        name = m.group(3).strip(" -–:,")
        return {"name": name or s, "qty": qty, "unit": unit}
    return {"name": s, "qty": 1, "unit": "db"}


def parse_servings(val: Any) -> int:
    if isinstance(val, (int, float)):
        return max(1, min(20, int(val)))
    if isinstance(val, list) and val:
        return parse_servings(val[0])
    if isinstance(val, str):
        m = re.search(r"(\d+)", val)
        if m:
            return max(1, min(20, int(m.group(1))))
    return 4


def parse_steps(instructions: Any) -> str:
    lines: list[str] = []
    if isinstance(instructions, str):
        lines.append(instructions.strip())
    elif isinstance(instructions, list):
        for idx, item in enumerate(instructions, 1):
            if isinstance(item, str):
                lines.append(f"{idx}. {item.strip()}")
            elif isinstance(item, dict):
                txt = item.get("text") or item.get("name") or ""
                if txt:
                    lines.append(f"{idx}. {str(txt).strip()}")
    return "\n".join(x for x in lines if x) or "Részletek az eredeti oldalon."


def scrape_recipe(url: str, source_site: str) -> dict[str, Any] | None:
    html = fetch_text(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")
    recipe_ld: dict[str, Any] | None = None

    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or script.get_text() or ""
        if not raw.strip():
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        found = find_json_ld_recipes(data)
        if found:
            recipe_ld = found[0]
            break

    if not recipe_ld:
        return None

    title = str(recipe_ld.get("name") or "").strip()
    if not title:
        return None

    raw_ings = recipe_ld.get("recipeIngredient") or []
    ingredients = [parse_ingredient_line(str(x)) for x in raw_ings if str(x).strip()][:25]
    if not ingredients:
        return None

    servings = parse_servings(recipe_ld.get("recipeYield"))
    steps = parse_steps(recipe_ld.get("recipeInstructions"))
    lower = (title + " " + " ".join(i["name"] for i in ingredients)).lower()
    category = "Leves" if "leves" in lower else "Főétel"

    return {
        "id": "gh-" + hex(abs(hash(url)) % (10**12))[2:],
        "title": title[:140],
        "category": category,
        "tags": [category, "Magyaros"],
        "time": "45 perc",
        "servings": servings,
        "icon": "🍲" if category == "Leves" else "🍽️",
        "sourceSite": source_site,
        "url": url,
        "ingredients": ingredients,
        "steps": steps[:2000],
    }


def main() -> None:
    recipes: list[dict[str, Any]] = []
    seen_titles: set[str] = set()

    for site, sitemap_url in SOURCES:
        urls = extract_sitemap_recipe_urls(sitemap_url, site, MAX_PER_SITE)
        count = 0
        for u in urls:
            if count >= MAX_PER_SITE:
                break
            rec = scrape_recipe(u, site)
            if not rec:
                continue
            key = f"{site}:{rec['title'].lower()}"
            if key in seen_titles:
                continue
            seen_titles.add(key)
            recipes.append(rec)
            count += 1
            time.sleep(0.4)

    out_path = Path("receptek.json")
    payload = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "source": "GitHub Actions receptgyűjtő (sitemap + JSON-LD)",
        "crossSiteDedup": False,
        "recipes": recipes,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(recipes)} recipes to {out_path}")


if __name__ == "__main__":
    main()
