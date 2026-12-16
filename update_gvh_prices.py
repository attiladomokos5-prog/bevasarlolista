import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).parent
OUTPUT_PATH = BASE_DIR / "gvh_arak.json"

API_BASE_URLS = [
    "https://arfigyelo.gvh.hu/api/products",
    "https://arfigyelo.gvh.hu/api/v1/products",
]

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Keresési kifejezések és egység-normalizálás a bevásárlólista kulcsaihoz
TRACKED_ITEMS: dict[str, dict[str, Any]] = {
    "csirkemell": {"query": "csirkemell", "unit": "kg"},
    "sertéscomb": {"query": "sertéscomb", "unit": "kg"},
    "marhalábszár": {"query": "marhalábszár", "unit": "kg"},
    "darált hús": {"query": "darált hús", "unit": "kg"},
    "füstölt kolbász": {"query": "füstölt kolbász", "unit": "kg"},
    "burgonya": {"query": "burgonya", "unit": "kg"},
    "vöröshagyma": {"query": "vöröshagyma", "unit": "kg"},
    "fokhagyma": {"query": "fokhagyma", "unit": "db"},
    "tv paprika": {"query": "paprika", "unit": "db"},
    "paradicsom": {"query": "paradicsom", "unit": "db"},
    "sárgarépa": {"query": "sárgarépa", "unit": "kg"},
    "fehérrépa": {"query": "fehérrépa", "unit": "kg"},
    "savanyú káposzta": {"query": "savanyú káposzta", "unit": "kg"},
    "tejföl": {"query": "tejföl", "unit": "g", "per": 100},
    "tej": {"query": "tej", "unit": "l"},
    "tojás": {"query": "tojás", "unit": "db"},
    "trappista sajt": {"query": "trappista", "unit": "kg"},
    "túró": {"query": "túró", "unit": "g", "per": 250},
    "vaj": {"query": "vaj", "unit": "g", "per": 100},
    "étolaj": {"query": "étolaj", "unit": "l"},
    "liszt": {"query": "liszt", "unit": "kg"},
    "rizs": {"query": "rizs", "unit": "kg"},
    "tészta": {"query": "tészta", "unit": "g", "per": 500},
    "fűszerpaprika": {"query": "fűszerpaprika", "unit": "g", "per": 100},
    "kenyér": {"query": "kenyér", "unit": "kg"},
}

STORE_ALIASES: dict[str, str] = {
    "lidl": "lidl",
    "aldi": "aldi",
    "spar": "spar",
    "interspar": "spar",
    "tesco": "tesco",
    "penny": "penny",
    "auchan": "auchan",
    "cba": "cba",
    "prima": "cba",
    "príma": "cba",
    "coop": "coop",
    "real": "real",
    "reál": "real",
    "ecofamily": "ecofamily",
    "kifli": "kifli",
}

FALLBACK_ITEMS: dict[str, dict[str, Any]] = {
    "csirkemell": {
        "unit": "kg",
        "prices": {
            "lidl": 1890, "aldi": 1920, "spar": 2190, "tesco": 1990,
            "penny": 1850, "auchan": 1950, "cba": 2290, "coop": 2350,
            "real": 2250, "kifli": 2390,
        },
    },
    "burgonya": {
        "unit": "kg",
        "prices": {
            "lidl": 299, "aldi": 319, "spar": 369, "tesco": 329,
            "penny": 289, "auchan": 310, "cba": 389, "coop": 399,
            "real": 379, "kifli": 420,
        },
    },
}


def normalize_text(value: str) -> str:
    nfkd = unicodedata.normalize("NFKD", value.lower())
    without_accents = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", without_accents).strip()


def map_store_id(raw_name: str) -> str | None:
    norm = normalize_text(raw_name)
    for alias, store_id in STORE_ALIASES.items():
        if normalize_text(alias) in norm:
            return store_id
    return None


def parse_number(val: Any) -> float | None:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val) if val > 0 else None
    if isinstance(val, str):
        cleaned = val.replace("\xa0", " ").replace("Ft", "").replace("ft", "").replace(",", ".").strip()
        m = re.search(r"\d+(?:\.\d+)?", cleaned)
        if m:
            num = float(m.group(0))
            return num if num > 0 else None
    return None


def normalize_price_to_target(price: float, raw_unit_text: str, target_cfg: dict[str, Any]) -> int:
    target_unit = target_cfg["unit"]
    per = target_cfg.get("per", 1)
    unit_norm = normalize_text(raw_unit_text)

    # Ha egységár (pl. Ft/kg, Ft/l, Ft/db) érkezik
    if target_unit == "kg":
        if "100 g" in unit_norm or "100g" in unit_norm:
            return round(price * 10)
        if "g" in unit_norm and "kg" not in unit_norm:
            m = re.search(r"(\d+(?:\.\d+)?)\s*g", unit_norm)
            if m:
                grams = float(m.group(1))
                return round((price / grams) * 1000)
        return round(price)

    if target_unit == "l":
        if "100 ml" in unit_norm or "100ml" in unit_norm or "dl" in unit_norm:
            return round(price * 10)
        if "ml" in unit_norm and "l" not in unit_norm:
            m = re.search(r"(\d+(?:\.\d+)?)\s*ml", unit_norm)
            if m:
                ml = float(m.group(1))
                return round((price / ml) * 1000)
        return round(price)

    if target_unit == "g":
        # A bevásárlólistában a `per` (pl. 100, 250, 500) grammra vonatkozó árat várunk
        if "/kg" in unit_norm or "1 kg" in unit_norm or "1kg" in unit_norm:
            return round((price / 1000) * per)
        m = re.search(r"(\d+(?:\.\d+)?)\s*g", unit_norm)
        if m:
            grams = float(m.group(1))
            return round((price / grams) * per)
        return round(price)

    # db esetén
    m_pack = re.search(r"(\d+)\s*db", unit_norm)
    if m_pack and "/db" not in unit_norm:
        cnt = int(m_pack.group(1))
        if cnt > 1:
            return round(price / cnt)
    return round(price)


def fetch_json_url(url: str) -> Any | None:
    req = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "hu-HU,hu;q=0.9,en;q=0.7",
            "Referer": "https://arfigyelo.gvh.hu/",
        },
    )
    try:
        with urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except Exception:
        return None


def query_gvh_for_term(term: str) -> list[dict[str, Any]]:
    encoded = quote(term)
    candidates = [
        f"{API_BASE_URLS[0]}?search={encoded}&limit=30",
        f"{API_BASE_URLS[0]}?q={encoded}&limit=30",
        f"{API_BASE_URLS[1]}?search={encoded}&limit=30",
    ]
    for url in candidates:
        data = fetch_json_url(url)
        if isinstance(data, list) and data:
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            for key in ("items", "results", "data", "products", "content"):
                if isinstance(data.get(key), list) and data[key]:
                    return [x for x in data[key] if isinstance(x, dict)]
    return []


def extract_store_prices_from_records(records: list[dict[str, Any]], target_cfg: dict[str, Any]) -> dict[str, int]:
    best_by_store: dict[str, int] = {}

    def visit(node: Any, current_store: str | None = None, current_unit: str = "") -> None:
        if isinstance(node, list):
            for entry in node:
                visit(entry, current_store, current_unit)
            return
        if not isinstance(node, dict):
            return

        store_candidate = (
            node.get("store")
            or node.get("storeName")
            or node.get("chain")
            or node.get("merchant")
            or node.get("shop")
            or node.get("retailer")
        )
        store_id = current_store
        if isinstance(store_candidate, str):
            mapped = map_store_id(store_candidate)
            if mapped:
                store_id = mapped
        elif isinstance(store_candidate, dict):
            s_name = store_candidate.get("name") or store_candidate.get("title") or ""
            mapped = map_store_id(str(s_name))
            if mapped:
                store_id = mapped

        unit_text = str(
            node.get("unit")
            or node.get("unitPriceUnit")
            or node.get("packageSize")
            or node.get("quantityUnit")
            or current_unit
            or ""
        )

        price_val = None
        for p_key in ("unitPrice", "price", "grossPrice", "currentPrice", "minPrice", "amount"):
            if p_key in node:
                parsed = parse_number(node.get(p_key))
                if parsed is not None:
                    price_val = parsed
                    break

        if price_val is not None and store_id:
            converted = normalize_price_to_target(price_val, unit_text, target_cfg)
            if converted > 0:
                if store_id not in best_by_store or converted < best_by_store[store_id]:
                    best_by_store[store_id] = converted

        for value in node.values():
            if isinstance(value, (dict, list)):
                visit(value, store_id, unit_text)

    visit(records)
    return best_by_store


def load_base_items() -> dict[str, dict[str, Any]]:
    if OUTPUT_PATH.exists():
        try:
            existing = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
            if isinstance(existing, dict) and isinstance(existing.get("items"), dict) and existing["items"]:
                return json.loads(json.dumps(existing["items"]))
        except Exception as exc:
            print(f"Figyelmeztetés: a meglévő {OUTPUT_PATH.name} nem olvasható ({exc}).")
    return json.loads(json.dumps(FALLBACK_ITEMS))


def main() -> None:
    now_hu = datetime.now(ZoneInfo("Europe/Budapest"))
    updated_at = now_hu.strftime("%Y. %m. %d. %H:%M")

    base_items = load_base_items()
    live_hits = 0

    for item_key, cfg in TRACKED_ITEMS.items():
        records = query_gvh_for_term(cfg["query"])
        live_prices = extract_store_prices_from_records(records, cfg)

        if live_prices:
            live_hits += 1
            existing_entry = base_items.get(item_key, {})
            merged_prices = dict(existing_entry.get("prices", {}))
            merged_prices.update(live_prices)

            entry_out: dict[str, Any] = {
                "unit": cfg["unit"],
                "prices": merged_prices,
            }
            if "per" in cfg:
                entry_out["per"] = cfg["per"]
            base_items[item_key] = entry_out

    if live_hits > 0:
        source_label = f"GVH Árfigyelő élő lekérés ({live_hits}/{len(TRACKED_ITEMS)} tétel frissítve)"
    else:
        source_label = "GVH Árfigyelő (tartalék/meglévő árak – élő API nem adott adatot)"

    payload = {
        "updated_at": updated_at,
        "source": source_label,
        "items": base_items,
    }

    OUTPUT_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Kész: {OUTPUT_PATH} frissítve ({updated_at}) | Élő találatok: {live_hits}/{len(TRACKED_ITEMS)}")


if __name__ == "__main__":
    main()
