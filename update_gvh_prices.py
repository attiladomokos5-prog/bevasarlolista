import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).parent
OUTPUT_PATH = BASE_DIR / "gvh_arak.json"

SEARCH_BASE_URL = "https://arfigyelo.gvh.hu/api/search"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

TRACKED_ITEMS: dict[str, dict[str, Any]] = {
    "csirkemell": {
        "query": "csirkemell",
        "unit": "kg",
        "must_contain": ["csirkemell"],
        "exclude": ["sajt", "kenheto", "felvagott", "pastetom", "konzerv", "sonkas"],
        "min_price": 900,
        "max_price": 5500,
    },
    "sertéscomb": {
        "query": "sertéscomb",
        "unit": "kg",
        "must_contain": ["sertescomb"],
        "exclude": ["konzerv", "felvagott", "sonka"],
        "min_price": 900,
        "max_price": 5500,
    },
    "marhalábszár": {
        "query": "marhalábszár",
        "unit": "kg",
        "must_contain": ["marha"],
        "exclude": ["konzerv", "kutya", "macska"],
        "min_price": 1500,
        "max_price": 12000,
    },
    "darált hús": {
        "query": "darálthús",
        "unit": "kg",
        "must_contain": ["daralthús", "daralthusz", "daralt hus"],
        "exclude": ["kutya", "macska", "konzerv"],
        "min_price": 900,
        "max_price": 6500,
    },
    "füstölt kolbász": {
        "query": "füstölt kolbász",
        "unit": "kg",
        "must_contain": ["kolbasz"],
        "exclude": ["sajt", "chips", "csipsz", "krem"],
        "min_price": 1200,
        "max_price": 10000,
    },
    "burgonya": {
        "query": "burgonya",
        "unit": "kg",
        "must_contain": ["burgonya"],
        "exclude": ["csipsz", "chips", "pure", "pehely", "krokett"],
        "min_price": 120,
        "max_price": 1500,
    },
    "vöröshagyma": {
        "query": "vöröshagyma",
        "unit": "kg",
        "must_contain": ["voroshagyma", "hagyma"],
        "exclude": ["sult", "granulatum", "por", "lilahagyma"],
        "min_price": 120,
        "max_price": 1500,
    },
    "lilahagyma": {
        "query": "lilahagyma",
        "unit": "kg",
        "must_contain": ["lilahagyma"],
        "exclude": ["sult", "granulatum", "por"],
        "min_price": 120,
        "max_price": 1800,
    },
    "fokhagyma": {
        "query": "fokhagyma",
        "unit": "db",
        "must_contain": ["fokhagyma"],
        "exclude": ["krem", "paszta", "granulatum", "por"],
        "min_price": 25,
        "max_price": 1500,
    },
    "tv paprika": {
        "query": "tv paprika",
        "unit": "db",
        "must_contain": ["paprika"],
        "exclude": ["fuszerpaprika", "orolt", "krem", "csipos", "konzerv", "savanyu"],
        "min_price": 40,
        "max_price": 1500,
    },
    "paradicsom": {
        "query": "paradicsom",
        "unit": "db",
        "must_contain": ["paradicsom"],
        "exclude": ["pure", "suritmeny", "le", "szosz", "konzerv", "passata", "ketchup"],
        "min_price": 40,
        "max_price": 1500,
    },
    "sárgarépa": {
        "query": "sárgarépa",
        "unit": "kg",
        "must_contain": ["sargarepa", "repa"],
        "exclude": ["le", "pure", "feherrepa"],
        "min_price": 120,
        "max_price": 1500,
    },
    "fehérrépa": {
        "query": "fehérrépa",
        "unit": "kg",
        "must_contain": ["feherrepa", "petrezselyemgyoker", "gyoker"],
        "exclude": ["sargarepa"],
        "min_price": 120,
        "max_price": 2500,
    },
    "savanyú káposzta": {
        "query": "savanyú káposzta",
        "unit": "kg",
        "must_contain": ["kaposzta"],
        "exclude": ["edes", "fejes"],
        "min_price": 150,
        "max_price": 2500,
    },
    "tejföl": {
        "query": "tejföl",
        "unit": "g",
        "per": 100,
        "must_contain": ["tejfol"],
        "exclude": ["novenyi", "vegan"],
        "min_price": 50,
        "max_price": 800,
    },
    "tejszín": {
        "query": "tejszín",
        "unit": "l",
        "must_contain": ["tejszin"],
        "exclude": ["spray", "hab", "novenyi"],
        "min_price": 400,
        "max_price": 4000,
    },
    "tej": {
        "query": "tej",
        "unit": "l",
        "must_contain": ["tej"],
        "exclude": ["suritett", "kokusz", "mandula", "zab", "szoja", "tejpor", "rizs", "kakao", "kakaos", "ital"],
        "min_price": 180,
        "max_price": 1200,
    },
    "tojás": {
        "query": "tojás",
        "unit": "db",
        "must_contain": ["tojas"],
        "exclude": ["teszta", "likor", "festek", "hab", "csoki"],
        "min_price": 40,
        "max_price": 300,
    },
    "trappista sajt": {
        "query": "trappista sajt",
        "unit": "kg",
        "must_contain": ["trappista"],
        "exclude": ["kenheto", "fustolt"],
        "min_price": 1400,
        "max_price": 7500,
    },
    "túró": {
        "query": "túró",
        "unit": "g",
        "per": 250,
        "must_contain": ["turo"],
        "exclude": ["rudi", "krem", "desszert", "gomboc", "torta", "szelet"],
        "min_price": 150,
        "max_price": 2000,
    },
    "vaj": {
        "query": "vaj",
        "unit": "g",
        "per": 100,
        "must_contain": ["vaj"],
        "exclude": ["krem", "margarin", "mogyorovaj", "sos"],
        "min_price": 150,
        "max_price": 2000,
    },
    "étolaj": {
        "query": "étolaj",
        "unit": "l",
        "must_contain": ["olaj"],
        "exclude": ["motor", "keno", "naptej", "illo", "spray"],
        "min_price": 350,
        "max_price": 3500,
    },
    "liszt": {
        "query": "liszt",
        "unit": "kg",
        "must_contain": ["liszt"],
        "exclude": ["keverek", "panirmorzsa"],
        "min_price": 120,
        "max_price": 1500,
    },
    "rizs": {
        "query": "rizs",
        "unit": "kg",
        "must_contain": ["rizs"],
        "exclude": ["tejberizs", "puding", "ital", "tej", "puffasztott"],
        "min_price": 200,
        "max_price": 2500,
    },
    "tészta": {
        "query": "tészta",
        "unit": "g",
        "per": 500,
        "must_contain": ["teszta"],
        "exclude": ["leves", "gyors", "kesz", "nyers"],
        "min_price": 120,
        "max_price": 2000,
    },
    "fűszerpaprika": {
        "query": "fűszerpaprika",
        "unit": "g",
        "per": 100,
        "must_contain": ["paprika"],
        "exclude": ["krem", "paszta", "friss", "tv"],
        "min_price": 150,
        "max_price": 4000,
    },
    "kenyér": {
        "query": "kenyér",
        "unit": "kg",
        "must_contain": ["kenyer"],
        "exclude": ["zsemle", "kifli", "morzsa", "piritos", "szeletelt kalacs"],
        "min_price": 250,
        "max_price": 3000,
    },
    "cukor": {
        "query": "kristálycukor",
        "unit": "kg",
        "must_contain": ["cukor"],
        "exclude": ["porcukor", "vanilias", "szorop", "kocka"],
        "min_price": 150,
        "max_price": 1500,
    },
    "mustár": {
        "query": "mustár",
        "unit": "kg",
        "must_contain": ["mustar"],
        "exclude": ["mag"],
        "min_price": 300,
        "max_price": 4000,
    },
    "ketchup": {
        "query": "ketchup",
        "unit": "kg",
        "must_contain": ["ketchup"],
        "exclude": [],
        "min_price": 400,
        "max_price": 4000,
    },
    "majonéz": {
        "query": "majonéz",
        "unit": "kg",
        "must_contain": ["majonez"],
        "exclude": [],
        "min_price": 600,
        "max_price": 6000,
    },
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


def normalize_text(value: str, collapse_spaces: bool = False) -> str:
    nfkd = unicodedata.normalize("NFKD", value.lower())
    without_accents = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    cleaned = re.sub(r"\s+", "" if collapse_spaces else " ", without_accents)
    return cleaned.strip()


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


def compute_normalized_price(
    amount: float,
    unit_amount: float | None,
    product_unit: str,
    packaging: str,
    target_cfg: dict[str, Any],
) -> int | None:
    target_unit = target_cfg["unit"]
    per = target_cfg.get("per", 1)
    u_norm = normalize_text(product_unit)
    pkg_num = parse_number(packaging)

    base_unit_price: float | None = unit_amount if (unit_amount is not None and unit_amount > 0) else None
    if base_unit_price is None:
        if pkg_num is not None and pkg_num > 0:
            base_unit_price = amount / pkg_num
        else:
            base_unit_price = amount

    if target_unit == "kg":
        if u_norm in ("kg", ""):
            return round(base_unit_price)
        if u_norm in ("g", "dkg"):
            mult = 100.0 if u_norm == "dkg" else 1000.0
            return round(base_unit_price * mult)
        return round(base_unit_price)

    if target_unit == "l":
        if u_norm in ("l", "liter", ""):
            return round(base_unit_price)
        if u_norm in ("dl", "cl", "ml"):
            mult = 10.0 if u_norm == "dl" else (100.0 if u_norm == "cl" else 1000.0)
            return round(base_unit_price * mult)
        return round(base_unit_price)

    if target_unit == "g":
        if u_norm in ("kg", ""):
            return round((base_unit_price / 1000.0) * per)
        if u_norm in ("g", "dkg"):
            grams_per_unit = 10.0 if u_norm == "dkg" else 1.0
            price_per_g = base_unit_price / grams_per_unit
            return round(price_per_g * per)
        return round(base_unit_price)

    return round(base_unit_price)


def fetch_search_products(term: str) -> list[dict[str, Any]]:
    url = f"{SEARCH_BASE_URL}?q={quote(term)}&limit=48&offset=0&order=relevance"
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
            data = json.loads(raw)
            products = data.get("products") if isinstance(data, dict) else None
            if isinstance(products, list):
                return [p for p in products if isinstance(p, dict)]
    except HTTPError as exc:
        print(f"HTTP hiba ({term}): {exc.code} {exc.reason}")
    except URLError as exc:
        print(f"Hálózati hiba ({term}): {exc.reason}")
    except Exception as exc:
        print(f"Általános hiba ({term}): {exc}")
    return []


def extract_prices_for_item(products: list[dict[str, Any]], target_cfg: dict[str, Any]) -> dict[str, int]:
    best_by_store: dict[str, int] = {}
    must_contain = [normalize_text(tok, collapse_spaces=True) for tok in target_cfg.get("must_contain", [])]
    exclude_tokens = [normalize_text(tok, collapse_spaces=True) for tok in target_cfg.get("exclude", [])]
    min_price = target_cfg.get("min_price", 1)
    max_price = target_cfg.get("max_price", 1_000_000)

    for prod in products:
        prod_name_compact = normalize_text(str(prod.get("name") or ""), collapse_spaces=True)
        if must_contain and not any(tok in prod_name_compact for tok in must_contain):
            continue
        if exclude_tokens and any(tok in prod_name_compact for tok in exclude_tokens):
            continue

        product_unit = str(prod.get("unit") or prod.get("unitTitle") or "")
        packaging = str(prod.get("packaging") or "")
        chains = prod.get("pricesOfChainStores")
        if not isinstance(chains, list):
            continue

        for chain in chains:
            if not isinstance(chain, dict):
                continue
            store_id = map_store_id(str(chain.get("name") or ""))
            if not store_id:
                continue

            prices_list = chain.get("prices")
            if not isinstance(prices_list, list):
                continue

            for p_entry in prices_list:
                if not isinstance(p_entry, dict):
                    continue
                amount = parse_number(p_entry.get("amount"))
                if amount is None:
                    continue
                unit_amount = parse_number(p_entry.get("unitAmount"))
                converted = compute_normalized_price(
                    amount=amount,
                    unit_amount=unit_amount,
                    product_unit=product_unit,
                    packaging=packaging,
                    target_cfg=target_cfg,
                )
                if converted is not None and min_price <= converted <= max_price:
                    if store_id not in best_by_store or converted < best_by_store[store_id]:
                        best_by_store[store_id] = converted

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
        products = fetch_search_products(cfg["query"])
        live_prices = extract_prices_for_item(products, cfg)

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
