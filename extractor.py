"""
extractor.py – Fázis 2: LLM alapú lekérdezés-kinyerő

A felhasználó nyers szövegéből strukturált JSON adatot nyerünk ki
egy lokális Ollama modell segítségével (HTTP API).

Visszaadott séma:
{
    "brand":        str | None,
    "product_name": str | None,
    "model_number": str | None,
    "color":        str | None,
    "size":         list[float] | None,
    "unit":         str | None
}
"""

import json
import re
import requests

from brand_matcher import correct_brand, load_brands_from_qdrant
from color_matcher import extract_color
from size_matcher import extract_size_and_unit
from config import OLLAMA_MODEL, OLLAMA_URL


# ──────────────────────────────────────────────────────────────────────────────
# System Prompt – Few-Shot JSON kimenet
# ──────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """Te egy termékadatbázis-kereső asszisztens vagy. \
A bemenet egy természetes nyelvű termék leírás, valószínűleg magyarul.

FELADATOD: Kizárólag érvényes JSON objektumot adj vissza. \
Semmi más szöveget NE írj – sem magyarázatot, sem üdvözlést, \
sem megjegyzést. CSAK a JSON objektum szerepeljen a válaszban.

A JSON séma PONTOSAN így nézzen ki (6 mező, semmi más):
{
  "brand": "<gyártó/márka neve, vagy null>",
  "product_name": "<a termék ÁLTALÁNOS megnevezése. FONTOS: Mindig hagyd benne a funkciót vagy a kontextust, ha a felhasználó megadta (pl. 'WC bekötő elem', 'tetőfólia', 'esővízgyűjtő cső')! NE csupaszítsd le túlzottan!>",
  "model_number": "<a termék PONTOS típusjelzése, modellszáma vagy széria neve, pl. 'DDF482', 'V15', 'GWS 18-125' – csak alfanumerikus kód/szám, ha felismerhető, egyébként null>",
  "color": "<szín magyarul, vagy null>",
  "size": [<szám1>, <szám2>],
  "unit": "<mértékegység, pl. cm, mm, kg, l, db, m2, vagy null>"
}

SZABÁLYOK:
1. Szigorú másolási szabály: TILOS a szavakat átalakítanod, ragoznod vagy összevonnod! A termék nevét, típusát és fantázianevét (pl. 'Putzgrund') pontosan úgy másold ki, ahogy a bemenetben szerepel. Ne próbáld meg kijavítani a helyesírást!
2. A "size" mező MINDIG lista legyen, soha ne sima szám. Példák: [50] vagy [60, 30].
3. Ha méret nem azonosítható, a "size" értéke null (nem üres lista!).
4. Ha bármely mező bizonytalan vagy hiányzik, az értéke null legyen.
5. A listában lévő számok legyenek numerikus típusúak (ne sztring).
6. MODELLSZÁM (model_number): Pontos kódok (pl. 'GWS 18-125') vagy egyedi fantázianevek (pl. 'Putzgrund', 'Akropol'). A fantázianeveket KÖTELEZŐ leválasztani a terméknévről és ide tenni! Ne keverd a terméknévvel!
7. A JSON-on kívül semmit ne írj.

PÉLDÁK (Few-Shot – kövesd ezt a mintát!):

Bemenet: "Bosch GWS 18-125 sarokcsiszoló"
Kimenet: {"brand":"Bosch","product_name":"sarokcsiszoló","model_number":"GWS 18-125","color":null,"size":null,"unit":null}

Bemenet: "Makita DDF482 18V akkus fúrócsavarozó"
Kimenet: {"brand":"Makita","product_name":"akkus fúrócsavarozó","model_number":"DDF482","color":null,"size":null,"unit":null}

Bemenet: "60x30 cm fehér Lasselsberger járólap"
Kimenet: {"brand":"Lasselsberger","product_name":"járólap","model_number":null,"color":"fehér","size":[60,30],"unit":"cm"}

Bemenet: "Baumit Putzgrund alapozó 25kg"
Kimenet: {"brand":"Baumit","product_name":"alapozó","model_number":"Putzgrund","color":null,"size":[25],"unit":"kg"}

Bemenet: "2 collos rézcső idom"
Kimenet: {"brand":null,"product_name":"rézcső idom","model_number":null,"color":null,"size":[2],"unit":"coll"}

Bemenet: "bekötő elem esővízgyűjtőhöz"
Kimenet: {"brand":null,"product_name":"esővízgyűjtő bekötő elem","model_number":null,"color":null,"size":null,"unit":null}

Bemenet: "bosch gws 18-125 akkus sarokcsiszoló 125mm kék"
Kimenet: {"brand":"Bosch","product_name":"akkus sarokcsiszoló","model_number":"GWS 18-125","color":"kék","size":[125],"unit":"mm"}

Bemenet: "fehér falfesték 5 liter"
Kimenet: {"brand":null,"product_name":"falfesték","model_number":null,"color":"fehér","size":[5],"unit":"liter"}"""


# ──────────────────────────────────────────────────────────────────────────────
# Ollama HTTP hívás
# ──────────────────────────────────────────────────────────────────────────────

def _call_ollama(raw_text: str) -> str:
    """
    Elküldi a kérést a lokális Ollama instance-nak és visszaadja
    a modell nyers szöveges válaszát.

    A "format": "json" paraméterrel kényszerítjük a natív JSON módot,
    csökkentve a regex fallback szükségességét.
    """
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": raw_text},
        ],
        "stream": False,
        "format": "json",   # Ollama Strict JSON Mode
        "options": {
            "temperature": 0.0,
            "num_predict": 256,
        },
    }

    response = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=120,
    )
    response.raise_for_status()

    data = response.json()
    return data["message"]["content"]


# ──────────────────────────────────────────────────────────────────────────────
# JSON parsolás (fallback logikával)
# ──────────────────────────────────────────────────────────────────────────────

def _safe_parse_json(raw: str) -> dict:
    """
    JSON parsolás robusztus fallback logikával:
    1. Közvetlen json.loads() próba (a JSON mode miatt általában elegendő)
    2. Ha sikertelen: regex-szel kivonja a {} blokkot
    3. Ha az is sikertelen: üres dict
    """
    raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Fallback: {} blokk kinyerése
    match = re.search(r'\{.*\}', raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    return {}


def _normalize_extracted(data: dict) -> dict:
    """
    Biztosítja, hogy az LLM válasza a várt sémával rendelkezik.
    - Hiányzó kulcsok pótlása null-lal
    - size biztosítása listává (ha sima szám érkezett)
    - size elemeinek float-tá alakítása
    """
    default = {
        "brand": None,
        "product_name": None,
        "model_number": None,
        "color": None,
        "size": None,
        "unit": None,
    }
    default.update({k: v for k, v in data.items() if k in default})

    size = default.get("size")
    if isinstance(size, (int, float)):
        default["size"] = [float(size)]
    elif isinstance(size, list):
        try:
            default["size"] = [float(x) for x in size]
        except (ValueError, TypeError):
            default["size"] = None

    return default


# ──────────────────────────────────────────────────────────────────────────────
# Fő kinyerő függvény
# ──────────────────────────────────────────────────────────────────────────────

def extract_query_params(raw_text: str) -> dict:
    """
    A felhasználói nyers szöveget elküldi a lokális Ollama modellnek,
    majd post-processing lépésként javítja a brand-et az ismert márkák
    listája alapján (Substring + Fuzzy matching).

    Paraméterek:
        raw_text: A felhasználó által beírt szabad szöveges lekérdezés.

    Visszatérési érték:
        {
            "brand":        str | None,  ← már javított érték
            "product_name": str | None,
            "model_number": str | None,
            "color":        str | None,
            "size":         list[float] | None,
            "unit":         str | None,
        }
    """
    raw_output = _call_ollama(raw_text)
    parsed     = _safe_parse_json(raw_output)
    result     = _normalize_extracted(parsed)

    # Brand post-processing: LLM tévesztésének javítása
    # Pl. "Baumacol" → "Baumit" (Qdrant cache + Substring/Fuzzy)
    result["brand"] = correct_brand(result.get("brand"), raw_text)
    
    # Szín kinyerése dedikált magyar szótárból (felülírja az LLM találatát a konzisztencia érdekében)
    result["color"] = extract_color(raw_text)

    # Méret és mértékegység determinisztikus kinyerése (felülírja az LLM hiányos adatait)
    matched_size, matched_unit = extract_size_and_unit(raw_text)
    if matched_size and matched_unit:
        result["size"] = matched_size
        result["unit"] = matched_unit

    return result