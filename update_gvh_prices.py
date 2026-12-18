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
        "query": "sütőmargarin",
        "unit": "kg",
        "must_contain": ["sutomargarin", "margarin"],
        "exclude": ["kenheto", "light", "csokkentett"],
        "min_price": 500,
        "max_price": 3500,
    },
    "tojas": {
        "query": "tojás",
        "unit": "db",
        "must_contain": ["tojas"],
        "exclude": ["teszta", "likor", "festek", "hab", "csoki"],
        "min_price": 40,
        "max_price": 300,
    },
    "fozotejszin": {
        "query": "főzőtejszín",
        "unit": "l",
        "must_contain": ["tejszin"],
        "exclude": ["habtejszin", "spray", "novenyi"],
        "min_price": 500,
        "max_price": 4500,
    },
    "habtejszin": {
        "query": "habtejszín",
        "unit": "l",
        "must_contain": ["habtejszin", "tejszin"],
        "exclude": ["fozotejszin", "spray", "novenyi"],
        "min_price": 600,
        "max_price": 5000,
    },
    "turodesszert": {
        "query": "túró rudi",
        "unit": "kg",
        "must_contain": ["turo", "rudi"],
        "exclude": ["joghurt", "puding", "szorbet"],
        "min_price": 1000,
        "max_price": 7500,
    },

    # --- Hús, hal, felvágott ---
    "sertescomb": {
        "query": "sertéscomb",
        "unit": "kg",
        "must_contain": ["sertescomb"],
        "exclude": ["konzerv", "felvagott", "sonka"],
        "min_price": 900,
        "max_price": 5500,
    },
    "serteskaraj": {
        "query": "sertéskaraj",
        "unit": "kg",
        "must_contain": ["serteskaraj", "karaj"],
        "exclude": ["konzerv", "felvagott", "fustolt"],
        "min_price": 1000,
        "max_price": 6000,
    },
    "daralt_serteshus": {
        "query": "darált sertéshús",
        "unit": "kg",
        "must_contain": ["daralt"],
        "exclude": ["marha", "kutya", "macska", "konzerv"],
        "min_price": 900,
        "max_price": 5500,
    },
    "sertesoldalas": {
        "query": "sertésoldalas",
        "unit": "kg",
        "must_contain": ["oldalas"],
        "exclude": ["fustolt", "konzerv"],
        "min_price": 1000,
        "max_price": 6500,
    },
    "sertestarja": {
        "query": "sertéstarja",
        "unit": "kg",
        "must_contain": ["tarja"],
        "exclude": ["fustolt", "felvagott"],
        "min_price": 1100,
        "max_price": 6500,
    },
    "egesz_csirke": {
        "query": "egész csirke",
        "unit": "kg",
        "must_contain": ["csirke", "tyuk"],
        "exclude": ["mell", "comb", "szarny", "maj", "zuzza", "konzerv"],
        "min_price": 600,
        "max_price": 3500,
    },
    "csirkemellfile": {
        "query": "csirkemellfilé",
        "unit": "kg",
        "must_contain": ["csirkemell"],
        "exclude": ["sajt", "kenheto", "felvagott", "pastetom", "konzerv", "sonkas"],
        "min_price": 900,
        "max_price": 5500,
    },
    "csirkecomb": {
        "query": "csirkecomb",
        "unit": "kg",
        "must_contain": ["csirkecomb"],
        "exclude": ["konzerv", "felvagott", "porkolt"],
        "min_price": 600,
        "max_price": 4000,
    },
    "csirkeszarny": {
        "query": "csirkeszárny",
        "unit": "kg",
        "must_contain": ["csirkeszarny"],
        "exclude": ["konzerv", "felvagott"],
        "min_price": 500,
        "max_price": 3500,
    },
    "pulykamellfile": {
        "query": "pulykamellfilé",
        "unit": "kg",
        "must_contain": ["pulykamell"],
        "exclude": ["sonka", "felvagott", "konzerv"],
        "min_price": 1200,
        "max_price": 6500,
    },
    "marhalabszar": {
        "query": "marhalábszár",
        "unit": "kg",
        "must_contain": ["marha"],
        "exclude": ["konzerv", "kutya", "macska"],
        "min_price": 1500,
        "max_price": 12000,
    },
    "daralt_marhahus": {
        "query": "darált marhahús",
        "unit": "kg",
        "must_contain_all": ["daralt", "marha"],
        "exclude": ["konzerv", "kutya", "macska"],
        "min_price": 1500,
        "max_price": 10000,
    },
    "feherpecsenye": {
        "query": "fehérpecsenye",
        "unit": "kg",
        "must_contain": ["feherpecsenye"],
        "exclude": ["konzerv"],
        "min_price": 1200,
        "max_price": 9000,
    },
    "serteszsir": {
        "query": "sertészsír",
        "unit": "kg",
        "must_contain": ["serteszsir", "zsir"],
        "exclude": ["kacsa", "liba", "krem"],
        "min_price": 500,
        "max_price": 3500,
    },
    "virsli": {
        "query": "virsli",
        "unit": "kg",
        "must_contain": ["virsli"],
        "exclude": ["sajtos", "vegan", "novenyi"],
        "min_price": 1000,
        "max_price": 7500,
    },
    "parizsi": {
        "query": "párizsi",
        "unit": "kg",
        "must_contain": ["parizsi", "parizer"],
        "exclude": ["vegan", "novenyi"],
        "min_price": 800,
        "max_price": 5500,
    },
    "teliszalami": {
        "query": "téliszalámi",
        "unit": "kg",
        "must_contain": ["teliszalami", "szalami"],
        "exclude": ["kutya", "macska", "chips"],
        "min_price": 2500,
        "max_price": 15000,
    },
    "pulykamell_sonka": {
        "query": "pulykamell sonka",
        "unit": "kg",
        "must_contain_all": ["pulyka", "sonka"],
        "exclude": [],
        "min_price": 1500,
        "max_price": 8500,
    },
    "sonka_sertescomb": {
        "query": "sertéscomb sonka",
        "unit": "kg",
        "must_contain": ["sonka"],
        "exclude": ["pulyka", "csirke"],
        "min_price": 1500,
        "max_price": 8500,
    },
    "szarazkolbasz": {
        "query": "szárazkolbász",
        "unit": "kg",
        "must_contain": ["kolbasz"],
        "exclude": ["sajt", "chips", "csipsz", "krem", "lecsó"],
        "min_price": 1500,
        "max_price": 12000,
    },
    "csaszarszalonna": {
        "query": "császárszalonna",
        "unit": "kg",
        "must_contain": ["csaszar", "szalonna"],
        "exclude": ["kolozsvari", "chips"],
        "min_price": 1200,
        "max_price": 7500,
    },
    "kolozsvari_szalonna": {
        "query": "kolozsvári szalonna",
        "unit": "kg",
        "must_contain": ["kolozsvari"],
        "exclude": ["chips"],
        "min_price": 1500,
        "max_price": 8500,
    },
    "pontyszelet": {
        "query": "pontyszelet",
        "unit": "kg",
        "must_contain": ["ponty"],
        "exclude": ["konzerv"],
        "min_price": 1500,
        "max_price": 9000,
    },
    "harcsafile": {
        "query": "harcsafilé",
        "unit": "kg",
        "must_contain": ["harcsa"],
        "exclude": ["konzerv"],
        "min_price": 2000,
        "max_price": 14000,
    },
    "tengeri_halfile": {
        "query": "tengeri halfilé",
        "unit": "kg",
        "must_contain": ["halfile", "hekk", "lazac", "tokehal", "pangasius"],
        "exclude": ["rud", "konzerv", "krem", "kutya", "macska"],
        "min_price": 1500,
        "max_price": 12000,
    },

    # --- Zöldség, gyümölcs, pékáru ---
    "alma": {
        "query": "alma",
        "unit": "kg",
        "must_contain": ["alma"],
        "exclude": ["le", "pure", "ecet", "kompot", "chips", "sult", "bab"],
        "min_price": 200,
        "max_price": 2000,
    },
    "korte": {
        "query": "körte",
        "unit": "kg",
        "must_contain": ["korte"],
        "exclude": ["le", "pure", "kompot", "palinka"],
        "min_price": 300,
        "max_price": 2500,
    },
    "foldieper": {
        "query": "földieper",
        "unit": "kg",
        "must_contain": ["eper", "szamoca"],
        "exclude": ["lekvar", "joghurt", "dzsem", "fagyi", "le", "szorp"],
        "min_price": 800,
        "max_price": 8000,
    },
    "banan": {
        "query": "banán",
        "unit": "kg",
        "must_contain": ["banan"],
        "exclude": ["chips", "le", "pure", "joghurt", "csoki"],
        "min_price": 300,
        "max_price": 2000,
    },
    "citrom": {
        "query": "citrom",
        "unit": "kg",
        "must_contain": ["citrom"],
        "exclude": ["le", "sav", "tea", "fu", "cukor", "krem", "illat"],
        "min_price": 300,
        "max_price": 2500,
    },
    "narancs": {
        "query": "narancs",
        "unit": "kg",
        "must_contain": ["narancs"],
        "exclude": ["le", "szorp", "csoki", "krem", "tea", "lekvar"],
        "min_price": 300,
        "max_price": 2500,
    },
    "paradicsom": {
        "query": "paradicsom",
        "unit": "kg",
        "must_contain": ["paradicsom"],
        "exclude": ["pure", "suritmeny", "le", "szosz", "konzerv", "passata", "ketchup"],
        "min_price": 300,
        "max_price": 4500,
    },
    "zoldpaprika": {
        "query": "zöldpaprika",
        "unit": "kg",
        "must_contain": ["paprika"],
        "exclude": ["fuszerpaprika", "orolt", "krem", "konzerv", "savanyu"],
        "min_price": 300,
        "max_price": 4500,
    },
    "sargarepa": {
        "query": "sárgarépa",
        "unit": "kg",
        "must_contain": ["sargarepa", "repa"],
        "exclude": ["le", "pure", "feherrepa"],
        "min_price": 120,
        "max_price": 1800,
    },
    "petrezselyemgyoker": {
        "query": "petrezselyemgyökér",
        "unit": "kg",
        "must_contain": ["petrezselyemgyoker", "feherrepa", "gyoker"],
        "exclude": ["sargarepa", "level", "szaritott"],
        "min_price": 250,
        "max_price": 3500,
    },
    "uborka": {
        "query": "kígyóuborka",
        "unit": "kg",
        "must_contain": ["uborka"],
        "exclude": ["csemege", "kovaszos", "konzerv", "savanyu"],
        "min_price": 250,
        "max_price": 3000,
    },
    "fokhagyma": {
        "query": "fokhagyma",
        "unit": "kg",
        "must_contain": ["fokhagyma"],
        "exclude": ["krem", "paszta", "granulatum", "por"],
        "min_price": 600,
        "max_price": 6000,
    },
    "voroshagyma": {
        "query": "vöröshagyma",
        "unit": "kg",
        "must_contain": ["voroshagyma", "hagyma"],
        "exclude": ["sult", "granulatum", "por", "lilahagyma", "fokhagyma"],
        "min_price": 120,
        "max_price": 1800,
    },
    "etkezesi_burgonya": {
        "query": "étkezési burgonya",
        "unit": "kg",
        "must_contain": ["burgonya"],
        "exclude": ["csipsz", "chips", "pure", "pehely", "krokett", "hasab", "ujburgonya"],
        "min_price": 120,
        "max_price": 1500,
    },
    "etkezesi_ujburgonya": {
        "query": "újburgonya",
        "unit": "kg",
        "must_contain": ["ujburgonya", "burgonya"],
        "exclude": ["csipsz", "chips", "pure", "pehely", "krokett", "hasab"],
        "min_price": 200,
        "max_price": 2500,
    },
    "fejes_kaposzta": {
        "query": "fejes káposzta",
        "unit": "kg",
        "must_contain": ["kaposzta"],
        "exclude": ["savanyu", "kelkaposzta", "voros", "kini"],
        "min_price": 120,
        "max_price": 1500,
    },
    "kelkaposzta": {
        "query": "kelkáposzta",
        "unit": "kg",
        "must_contain": ["kelkaposzta"],
        "exclude": [],
        "min_price": 150,
        "max_price": 2000,
    },
    "karfiol": {
        "query": "karfiol",
        "unit": "kg",
        "must_contain": ["karfiol"],
        "exclude": ["fagyasztott", "gyorsfagyasztott"],
        "min_price": 250,
        "max_price": 3000,
    },
    "brokkoli": {
        "query": "brokkoli",
        "unit": "kg",
        "must_contain": ["brokkoli"],
        "exclude": ["fagyasztott", "gyorsfagyasztott", "leves"],
        "min_price": 350,
        "max_price": 4000,
    },
    "fagy_zoldborso": {
        "query": "gyorsfagyasztott zöldborsó",
        "unit": "kg",
        "must_contain": ["zoldborso", "borso"],
        "exclude": ["konzerv", "szaritott"],
        "min_price": 400,
        "max_price": 3500,
    },
    "hasabburgonya": {
        "query": "hasábburgonya",
        "unit": "kg",
        "must_contain": ["hasabburgonya", "hasab"],
        "exclude": [],
        "min_price": 400,
        "max_price": 3500,
    },
    "fagy_brokkoli": {
        "query": "fagyasztott brokkoli",
        "unit": "kg",
        "must_contain": ["brokkoli"],
        "exclude": ["leves"],
        "min_price": 400,
        "max_price": 3500,
    },
    "feher_kenyer": {
        "query": "fehér kenyér",
        "unit": "kg",
        "must_contain": ["kenyer", "cipo", "vekni"],
        "exclude": ["felbarna", "teljes", "rozs", "zsemle", "kifli", "morzsa"],
        "min_price": 300,
        "max_price": 2500,
    },
    "felbarna_kenyer": {
        "query": "félbarna kenyér",
        "unit": "kg",
        "must_contain": ["felbarna"],
        "exclude": ["zsemle", "kifli", "morzsa"],
        "min_price": 300,
        "max_price": 2800,
    },
    "tk_kenyer": {
        "query": "teljes kiőrlésű kenyér",
        "unit": "kg",
        "must_contain_all": ["teljes", "kenyer"],
        "exclude": ["zsemle", "kifli", "morzsa"],
        "min_price": 400,
        "max_price": 3500,
    },
    "rozsos_kenyer": {
        "query": "rozsos kenyér",
        "unit": "kg",
        "must_contain": ["rozs"],
        "exclude": ["zsemle", "kifli", "morzsa", "chips"],
        "min_price": 400,
        "max_price": 3500,
    },
    "zsemle": {
        "query": "zsemle",
        "unit": "db",
        "must_contain": ["zsemle", "zsömle"],
        "exclude": ["morzsa", "hamburger"],
        "min_price": 30,
        "max_price": 350,
    },

    # --- Tartós élelmiszerek, italok ---
    "szarazteszta": {
        "query": "száraztészta",
        "unit": "g",
        "per": 500,
        "must_contain": ["teszta", "spagetti", "penne", "fusilli", "tarhonya"],
        "exclude": ["leves", "gyors", "kesz", "nyers"],
        "min_price": 120,
        "max_price": 2000,
    },
    "haztartasi_keksz": {
        "query": "háztartási keksz",
        "unit": "kg",
        "must_contain": ["keksz"],
        "exclude": ["csoki", "krem", "kutya", "kave"],
        "min_price": 600,
        "max_price": 4500,
    },
    "napraforgo_etolaj": {
        "query": "napraforgó étolaj",
        "unit": "l",
        "must_contain": ["olaj", "etolaj"],
        "exclude": ["oliva", "motor", "keno", "naptej", "illo", "spray"],
        "min_price": 350,
        "max_price": 2500,
    },
    "finomliszt": {
        "query": "finomliszt",
        "unit": "kg",
        "must_contain": ["finomliszt", "liszt"],
        "exclude": ["retes", "keverek", "panirmorzsa", "glutenmentes"],
        "min_price": 120,
        "max_price": 1200,
    },
    "retesliszt": {
        "query": "rétesliszt",
        "unit": "kg",
        "must_contain": ["retesliszt"],
        "exclude": [],
        "min_price": 120,
        "max_price": 1500,
    },
    "kristalycukor": {
        "query": "kristálycukor",
        "unit": "kg",
        "must_contain": ["cukor"],
        "exclude": ["porcukor", "vanilias", "szorop", "kocka"],
        "min_price": 150,
        "max_price": 1500,
    },
    "porcukor": {
        "query": "porcukor",
        "unit": "kg",
        "must_contain": ["porcukor"],
        "exclude": ["vanilias"],
        "min_price": 200,
        "max_price": 2000,
    },
    "extra_szuz_olivaolaj": {
        "query": "extra szűz olívaolaj",
        "unit": "l",
        "must_contain_all": ["oliva", "szuz"],
        "exclude": ["pogacsa", "spray"],
        "min_price": 1500,
        "max_price": 12000,
    },
    "olivapogacsa_olaj": {
        "query": "olívapogácsa olaj",
        "unit": "l",
        "must_contain": ["pogacsa", "pomace"],
        "exclude": [],
        "min_price": 1000,
        "max_price": 8000,
    },
    "csemegekukorica": {
        "query": "csemegekukorica konzerv",
        "unit": "kg",
        "must_contain": ["kukorica"],
        "exclude": ["dara", "liszt", "pehely", "chips", "popcorn", "fagyasztott"],
        "min_price": 500,
        "max_price": 4500,
    },
    "csemegeuborka": {
        "query": "csemegeuborka",
        "unit": "kg",
        "must_contain": ["csemegeuborka", "uborka"],
        "exclude": ["kigyo"],
        "min_price": 500,
        "max_price": 4000,
    },
    "narancsle": {
        "query": "narancslé",
        "unit": "l",
        "must_contain": ["narancsle", "narancs"],
        "exclude": ["szorp", "tea", "csoki", "friss"],
        "min_price": 250,
        "max_price": 2500,
    },
    "almale": {
        "query": "almalé",
        "unit": "l",
        "must_contain": ["almale", "alma"],
        "exclude": ["ecet", "pure", "kompot", "szorp"],
        "min_price": 200,
        "max_price": 2000,
    },
    "asvanyviz": {
        "query": "ásványvíz",
        "unit": "l",
        "must_contain": ["asvanyviz", "viz"],
        "exclude": ["izesitett", "szorp", "energia"],
        "min_price": 40,
        "max_price": 600,
    },
    "rizs": {
        "query": "rizs",
        "unit": "kg",
        "must_contain": ["rizs"],
        "exclude": ["tejberizs", "puding", "ital", "tej", "puffasztott"],
        "min_price": 200,
        "max_price": 2500,
    },
    "lencse": {
        "query": "lencse",
        "unit": "kg",
        "must_contain": ["lencse"],
        "exclude": ["konzerv", "chips", "teszta"],
        "min_price": 400,
        "max_price": 3500,
    },
    "foldimogyoro": {
        "query": "földimogyoró",
        "unit": "kg",
        "must_contain": ["foldimogyoro", "mogyoro"],
        "exclude": ["krem", "vaj", "csoki", "drazse"],
        "min_price": 800,
        "max_price": 6000,
    },
    "orolt_kave": {
        "query": "őrölt kávé",
        "unit": "kg",
        "must_contain": ["kave"],
        "exclude": ["szemes", "kapszula", "instant", "3in1", "ital", "tea"],
        "min_price": 2000,
        "max_price": 15000,
    },
    "tea": {
        "query": "filteres tea",
        "unit": "kg",
        "must_contain": ["tea"],
        "exclude": ["jegestea", "ice", "kanna", "csesze", "suti"],
        "min_price": 1500,
        "max_price": 25000,
    },
    "szemes_kave": {
        "query": "szemes kávé",
        "unit": "kg",
        "must_contain": ["szemes", "kave"],
        "exclude": ["orolt", "kapszula", "instant", "3in1", "ital"],
        "min_price": 2500,
        "max_price": 18000,
    },
    "kakaopor_10_12": {
        "query": "kakaópor 10-12%",
        "unit": "kg",
        "must_contain_all": ["kakao"],
        "must_contain": ["10", "11", "12"],
        "exclude": ["20", "22", "instant", "ital"],
        "min_price": 1200,
        "max_price": 10000,
    },
    "kakaopor_20_22": {
        "query": "kakaópor 20-22%",
        "unit": "kg",
        "must_contain_all": ["kakao"],
        "must_contain": ["20", "21", "22"],
        "exclude": ["10", "12", "instant", "ital"],
        "min_price": 1500,
        "max_price": 14000,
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
    must_contain_all = [normalize_text(tok, collapse_spaces=True) for tok in target_cfg.get("must_contain_all", [])]
    must_contain = [normalize_text(tok, collapse_spaces=True) for tok in target_cfg.get("must_contain", [])]
    exclude_tokens = [normalize_text(tok, collapse_spaces=True) for tok in target_cfg.get("exclude", [])]
    min_price = target_cfg.get("min_price", 1)
    max_price = target_cfg.get("max_price", 1_000_000)

    for prod in products:
        prod_name_compact = normalize_text(str(prod.get("name") or ""), collapse_spaces=True)
        if must_contain_all and not all(tok in prod_name_compact for tok in must_contain_all):
            continue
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
    return {}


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
        "stores": STORES,
        "items": base_items,
    }

    OUTPUT_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Kész: {OUTPUT_PATH} frissítve ({updated_at}) | Élő találatok: {live_hits}/{len(TRACKED_ITEMS)}")


if __name__ == "__main__":
    main()
