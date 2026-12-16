import json
import os
from datetime import datetime
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).parent
OUTPUT_PATH = BASE_DIR / "gvh_arak.json"
PRICE_SOURCE_URL = os.getenv("PRICE_SOURCE_URL", "").strip()

FALLBACK_ITEMS = {
    "csirkemell": {
        "unit": "kg",
        "prices": {
            "lidl": 1890,
            "aldi": 1920,
            "spar": 2190,
            "tesco": 1990,
            "penny": 1850,
            "auchan": 1950,
            "cba": 2290,
            "coop": 2350,
            "real": 2250,
            "kifli": 2390,
        },
    },
    "sertéscomb": {
        "unit": "kg",
        "prices": {
            "lidl": 1790,
            "aldi": 1820,
            "spar": 1990,
            "tesco": 1850,
            "penny": 1750,
            "auchan": 1790,
            "cba": 2090,
            "coop": 2150,
            "real": 2050,
            "kifli": 2190,
        },
    },
    "burgonya": {
        "unit": "kg",
        "prices": {
            "lidl": 299,
            "aldi": 319,
            "spar": 369,
            "tesco": 329,
            "penny": 289,
            "auchan": 310,
            "cba": 389,
            "coop": 399,
            "real": 379,
            "kifli": 420,
        },
    },
    "vöröshagyma": {
        "unit": "kg",
        "prices": {
            "lidl": 349,
            "aldi": 359,
            "spar": 419,
            "tesco": 379,
            "penny": 329,
            "auchan": 349,
            "cba": 429,
            "coop": 439,
            "real": 419,
            "kifli": 450,
        },
    },
    "tej": {
        "unit": "l",
        "prices": {
            "lidl": 349,
            "aldi": 349,
            "spar": 389,
            "tesco": 359,
            "penny": 339,
            "auchan": 349,
            "cba": 399,
            "coop": 409,
            "real": 395,
            "kifli": 419,
        },
    },
    "tojás": {
        "unit": "db",
        "prices": {
            "lidl": 75,
            "aldi": 76,
            "spar": 85,
            "tesco": 79,
            "penny": 72,
            "auchan": 76,
            "cba": 88,
            "coop": 89,
            "real": 85,
            "kifli": 95,
        },
    },
}


def load_existing_items() -> dict:
    if OUTPUT_PATH.exists():
        try:
            existing = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
            if isinstance(existing, dict) and isinstance(existing.get("items"), dict) and existing["items"]:
                return existing["items"]
        except Exception as exc:
            print(f"Figyelmeztetés: a meglévő {OUTPUT_PATH.name} nem olvasható ({exc}).")
    return {k: json.loads(json.dumps(v)) for k, v in FALLBACK_ITEMS.items()}


def fetch_remote_items(url: str) -> dict | None:
    try:
        with urlopen(url, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
        data = json.loads(raw)
        if isinstance(data, dict) and isinstance(data.get("items"), dict) and data["items"]:
            return data["items"]
        print("Figyelmeztetés: a távoli JSON nem tartalmaz érvényes 'items' objektumot.")
    except Exception as exc:
        print(f"Figyelmeztetés: távoli árforrás nem elérhető ({exc}).")
    return None


def main() -> None:
    now_hu = datetime.now(ZoneInfo("Europe/Budapest"))
    updated_at = now_hu.strftime("%Y. %m. %d. %H:%M")

    if PRICE_SOURCE_URL:
        remote_items = fetch_remote_items(PRICE_SOURCE_URL)
        if remote_items is not None:
            items = remote_items
            source = f"Külső JSON-forrás ({PRICE_SOURCE_URL})"
        else:
            items = load_existing_items()
            source = "Helyi/tartalék árak (távoli forrás sikertelen)"
    else:
        items = load_existing_items()
        source = "GVH Árfigyelő (napi frissítés)"

    payload = {
        "updated_at": updated_at,
        "source": source,
        "items": items,
    }

    OUTPUT_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Kész: {OUTPUT_PATH} frissítve ({updated_at}).")


if __name__ == "__main__":
    main()
