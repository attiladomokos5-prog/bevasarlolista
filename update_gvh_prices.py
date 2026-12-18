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

STORES: list[dict[str, str]] = [
    {"id": "lidl", "name": "Lidl"},
    {"id": "aldi", "name": "Aldi"},
    {"id": "spar", "name": "SPAR / INTERSPAR"},
    {"id": "tesco", "name": "Tesco"},
    {"id": "penny", "name": "Penny"},
    {"id": "auchan", "name": "Auchan"},
    {"id": "cba", "name": "CBA / Príma"},
    {"id": "coop", "name": "Coop"},
    {"id": "real", "name": "Reál"},
    {"id": "ecofamily", "name": "EcoFamily"},
    {"id": "kifli", "name": "Kifli.hu"},
]

# Mind a 104 árucikk külön kulccsal és pontosított szűrési szabályokkal
TRACKED_ITEMS: dict[str, dict[str, Any]] = {
    # --- Tej termékek ---
    "esl_tej_2_8": {
        "query": "ESL tej 2,8%",
        "unit": "l",
        "must_contain_all": ["tej"],
        "must_contain": ["2,8", "2.8"],
        "exclude": ["uht", "kokusz", "mandula", "zab", "szoja", "tejpor", "kakao", "kakaos", "ital"],
        "min_price": 200,
        "max_price": 1200,
    },
    "esl_tej_1_5": {
        "query": "ESL tej 1,5%",
        "unit": "l",
        "must_contain_all": ["tej"],
        "must_contain": ["1,5", "1.5"],
        "exclude": ["uht", "kokusz", "mandula", "zab", "szoja", "tejpor", "kakao", "kakaos", "ital"],
        "min_price": 200,
        "max_price": 1200,
    },
    "uht_tej_2_8": {
        "query": "UHT tej 2,8%",
        "unit": "l",
        "must_contain_all": ["tej"],
        "must_contain": ["2,8", "2.8"],
        "exclude": ["esl", "friss", "kokusz", "mandula", "zab", "szoja", "tejpor", "kakao", "kakaos", "ital"],
        "min_price": 180,
        "max_price": 1200,
    },
    "uht_tej_1_5": {
        "query": "UHT tej 1,5%",
        "unit": "l",
        "must_contain_all": ["tej"],
        "must_contain": ["1,5", "1.5"],
        "exclude": ["esl", "friss", "kokusz", "mandula", "zab", "szoja", "tejpor", "kakao", "kakaos", "ital"],
        "min_price": 180,
        "max_price": 1200,
    },
    "tejfol_20": {
        "query": "tejföl 20%",
        "unit": "g",
        "per": 100,
        "must_contain_all": ["tejfol"],
        "must_contain": ["20"],
        "exclude": ["12", "novenyi", "vegan"],
        "min_price": 50,
        "max_price": 800,
    },
    "tejfol_12": {
        "query": "tejföl 12%",
        "unit": "g",
        "per": 100,
        "must_contain_all": ["tejfol"],
        "must_contain": ["12"],
        "exclude": ["20", "novenyi", "vegan"],
        "min_price": 50,
        "max_price": 800,
    },
    "natur_joghurt": {
        "query": "natúr joghurt",
        "unit": "kg",
        "must_contain": ["joghurt"],
        "exclude": ["gyumolcs", "eper", "barack", "vanilia", "csoki", "krem", "ital", "szirup"],
        "min_price": 400,
        "max_price": 4000,
    },
    "kefir": {
        "query": "kefir",
        "unit": "kg",
        "must_contain": ["kefir"],
        "exclude": ["novenyi"],
        "min_price": 400,
        "max_price": 4000,
    },
    "tehenturo": {
        "query": "tehéntúró",
        "unit": "kg",
        "must_contain": ["turo"],
        "exclude": ["rudi", "krem", "desszert", "gomboc", "torta", "szelet", "szorbet"],
        "min_price": 800,
        "max_price": 5500,
    },
    "gyumolcsjoghurt": {
        "query": "gyümölcsjoghurt",
        "unit": "kg",
        "must_contain": ["joghurt"],
        "exclude": ["natur", "gorog"],
        "min_price": 400,
        "max_price": 4500,
    },
    "trappista_tomb": {
        "query": "trappista tömbsajt",
        "unit": "kg",
        "must_contain": ["trappista"],
        "exclude": ["szeletelt", "reszelt", "kenheto", "fustolt"],
        "min_price": 1400,
        "max_price": 7500,
    },
    "trappista_darabolt": {
        "query": "trappista darabolt sajt",
        "unit": "kg",
        "must_contain": ["trappista"],
        "exclude": ["szeletelt", "reszelt", "kenheto", "fustolt"],
        "min_price": 1400,
        "max_price": 7500,
    },
    "trappista_szeletelt": {
        "query": "trappista szeletelt sajt",
        "unit": "kg",
        "must_contain_all": ["trappista", "szeletelt"],
        "exclude": ["kenheto", "fustolt"],
        "min_price": 1600,
        "max_price": 8500,
    },
    "ementali": {
        "query": "ementáli sajt",
        "unit": "kg",
        "must_contain": ["ementali"],
        "exclude": ["kenheto"],
        "min_price": 2000,
        "max_price": 12000,
    },
    "cheddar": {
        "query": "cheddar sajt",
        "unit": "kg",
        "must_contain": ["cheddar"],
        "exclude": ["chips", "szosz", "por", "popcorn"],
        "min_price": 2000,
        "max_price": 12000,
    },
    "gouda": {
        "query": "gouda sajt",
        "unit": "kg",
        "must_contain": ["gouda"],
        "exclude": ["kenheto"],
        "min_price": 1800,
        "max_price": 10000,
    },
    "edami": {
        "query": "edami sajt",
        "unit": "kg",
        "must_contain": ["edami", "edam"],
        "exclude": ["kenheto"],
        "min_price": 1800,
        "max_price": 10000,
    },
    "camambert": {
        "query": "camembert",
        "unit": "kg",
        "must_contain": ["camembert", "camambert"],
        "exclude": ["panir", "rantott"],
        "min_price": 2200,
        "max_price": 12000,
    },
    "brie": {
        "query": "brie sajt",
        "unit": "kg",
        "must_contain": ["brie"],
        "exclude": [],
        "min_price": 2200,
        "max_price": 12000,
    },
    "feta": {
        "query": "feta sajt",
        "unit": "kg",
        "must_contain": ["feta"],
        "exclude": [],
        "min_price": 2000,
        "max_price": 12000,
    },
    "mozzarella": {
        "query": "mozzarella",
        "unit": "kg",
        "must_contain": ["mozzarella"],
        "exclude": ["pizza", "szosz", "rud"],
        "min_price": 1800,
        "max_price": 10000,
    },
    "omlesztett_sajt": {
        "query": "ömlesztett sajt",
        "unit": "kg",
        "must_contain": ["omlesztett", "sajtkrem", "macko", "medve"],
        "exclude": ["chips", "szosz"],
        "min_price": 1500,
        "max_price": 9000,
    },
    "margarin": {
        "query": "margarin",
        "unit": "kg",
        "must_contain": ["margarin"],
        "exclude": ["suto", "vaj"],
        "min_price": 600,
        "max_price": 4500,
    },
    "vaj": {
        "query": "vaj",
        "unit": "kg",
        "must_contain": ["vaj"],
        "exclude": ["krem", "margarin", "mogyorovaj", "sos"],
        "min_price": 1800,
        "max_price": 9000,
    },
    "vajkrem": {
        "query": "vajkrém",
        "unit": "g",
        "per": 100,
        "must_contain": ["vajkrem"],
        "exclude": ["margarin"],
        "min_price": 120,
        "max_price": 1200,
    },
    "sutomargarin": {
