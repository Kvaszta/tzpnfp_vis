"""
test_deepseek_v4_extractor.py – DeepSeek API Tesztkörnyezet

Önálló, izolált tesztszkript a DeepSeek v3/v4 modell értékeléséhez.
Ugyanazt a Few-Shot JSON prompting logikát használja, mint az extractor.py,
de a végpont a DeepSeek API-ra mutat (api.deepseek.com).

Célok:
  1. A DeepSeek modell kinyerési teljesítményének mérése
  2. Összehasonlítás az aktuális Qwen/Llama 7B modell kimenetével
  3. 15 nehéz teszteset futtatása (mértékegységek, ragozás, egybeírt számok)

Használat:
    python test_deepseek_v4_extractor.py

Konfiguráció:
    DEEPSEEK_API_KEY a .env fájlban (DEEPSEEK_API_KEY=sk-...)
"""

import json
import re
import time
import os
from datetime import datetime
from openai import OpenAI
from typing import Dict, Any

from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL, OLLAMA_URL, OLLAMA_MODEL, GEMINI_API_KEY, GEMINI_MODEL
import requests

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None


# ──────────────────────────────────────────────────────────────────────────────
# System Prompt (ugyanaz, mint extractor.py-ban)
# ──────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """Te egy professzionális építőipari és barkács keresőmotor adatkinyerő (extractor) modulja vagy.
FELADATOD: A felhasználó nyers, magyar nyelvű kereséséből kinyerni a termék 6 alapvető tulajdonságát.
VÁLASZ FORMÁTUMA: Kizárólag egyetlen, érvényes JSON objektumot adj vissza. Tilos bármilyen magyarázat, üdvözlés vagy markdown kódblokk!

A JSON SÉMA:
{
  "brand": "<Márkanév alapalakban, vagy null>",
  "product_name": "<A termék neve kontextussal együtt, modellszám és méret nélkül, vagy null>",
  "model_number": "<Alfanumerikus azonosító vagy fantázianév, vagy null>",
  "color": "<Szín magyarul, vagy null>",
  "size": [<szám1>, <szám2>] (KIZÁRÓLAG LISTA LEHET, törtek tizedesként, vagy null),
  "unit": "<Mértékegység, vagy null>"
}

SZIGORÚ SZABÁLYOK:
1. TERMÉKNÉV (product_name): Őrizd meg a kontextust! A funkciót soha ne vágd le. (pl. "bekötő elem esővízgyűjtőhöz" -> "esővízgyűjtő bekötő elem"). Modellszámot, színt, méretet NE tartalmazzon!
2. MÁRKA (brand): Ragozatlan alapalakot használj (pl. "Makitat" -> "Makita"). Mértékegység (pl. KG) nem márka!
3. MODELLSZÁM (model_number): Pontos kódok (pl. 'GWS 18-125') vagy egyedi fantázianevek (pl. 'Putzgrund', 'Akropol'). A fantázianeveket KÖTELEZŐ leválasztani a terméknévről és ide tenni! Ne keverd a terméknévvel!
4. MÉRET (size): MINDIG LISTA! Ha egy érték van, akkor is pl. [25]. Ha tartomány, akkor pl. [0, 4]. Törteket tizedestörtként írj (pl. "3/4 col" -> [0.75]).
5. EGYSÉG (unit): A számtól egyértelműen leválasztva (pl. "mm", "kg", "col").

PÉLDÁK (EDGE CASES):

Bemenet: "Akropol okker 2 kg"
Kimenet: {"brand": "Akropol", "product_name": "festék", "model_number": null, "color": "okker", "size": [2.0], "unit": "kg"}

Bemenet: "125-ös vágókorong 1mm"
Kimenet: {"brand": null, "product_name": "vágókorong", "model_number": null, "color": null, "size": [125.0, 1.0], "unit": "mm"}

Bemenet: "sárga homok 0-4mm frakció"
Kimenet: {"brand": null, "product_name": "homok", "model_number": null, "color": "sárga", "size": [0.0, 4.0], "unit": "mm"}

Bemenet: "Bosch GWS18-125"
Kimenet: {"brand": "Bosch", "product_name": null, "model_number": "GWS 18-125", "color": null, "size": null, "unit": null}

Bemenet: "bekötő elem esővízgyűjtőhöz"
Kimenet: {"brand": null, "product_name": "esővízgyűjtő bekötő elem", "model_number": null, "color": null, "size": null, "unit": null}

Bemenet: "3/4 colos sárgaréz szféragömb"
Kimenet: {"brand": null, "product_name": "szféragömb", "model_number": null, "color": "sárgaréz", "size": [0.75], "unit": "col"}
"""


# ──────────────────────────────────────────────────────────────────────────────
# 15 nehéz teszteset
# ──────────────────────────────────────────────────────────────────────────────

TEST_CASES: list[dict] = [
    # Nehézség: egybeírt modellszám
    {
        "id": 1,
        "query": "Bosch GWS18-125 sarokcsiszoló",
        "expected": {"brand": "Bosch", "product_name": "sarokcsiszoló",
                     "model_number": "GWS 18-125", "color": None, "size": None, "unit": None},
        "difficulty": "Egybeírt modellszám",
    },
    # Nehézség: kisbetűs márka
    {
        "id": 2,
        "query": "makita fúrócsavarozó 18v",
        "expected": {"brand": "Makita", "product_name": "fúrócsavarozó",
                     "model_number": None, "color": None, "size": [18.0], "unit": "v"},
        "difficulty": "Kisbetűs márka",
    },
    # Nehézség: méret + egység + szín
    {
        "id": 3,
        "query": "60x30 cm-es fehér Lasselsberger csempe",
        "expected": {"brand": "Lasselsberger", "product_name": "csempe",
                     "model_number": None, "color": "fehér", "size": [60, 30], "unit": "cm"},
        "difficulty": "Méret+egység+szín",
    },
    # Nehézség: coll mértékegység
    {
        "id": 4,
        "query": "2 collos rézcső idom",
        "expected": {"brand": None, "product_name": "rézcső idom",
                     "model_number": None, "color": ["réz", None], "size": [2.0], "unit": ["col", "coll"]},
        "difficulty": "Coll mértékegység",
    },
    # Nehézség: kisbetűs márka + mm méret
    {
        "id": 5,
        "query": "knauf gipszkarton 12.5mm",
        "expected": {"brand": "Knauf", "product_name": "gipszkarton",
                     "model_number": None, "color": None, "size": [12.5], "unit": "mm"},
        "difficulty": "Kisbetűs márka + mm",
    },
    # Nehézség: összetett márkanév
    {
        "id": 6,
        "query": "weber dr elastic ragasztó 25kg",
        "expected": {"brand": "Weber", "product_name": "ragasztó",
                     "model_number": "dr elastic", "color": None, "size": [25], "unit": "kg"},
        "difficulty": "Összetett márkanév + fantázianév",
    },
    # Nehézség: szín + frakció méret
    {
        "id": 7,
        "query": "sárga homok 0-4mm frakció",
        "expected": {"brand": None, "product_name": "homok",
                     "model_number": None, "color": "sárga", "size": [0.0, 4.0], "unit": "mm"},
        "difficulty": "Szín + tartomány méret",
    },
    # Nehézség: fantázianév modellszámként
    {
        "id": 8,
        "query": "Baumit Putzgrund alapozó",
        "expected": {"brand": "Baumit", "product_name": "alapozó",
                     "model_number": "Putzgrund", "color": None, "size": None, "unit": None},
        "difficulty": "Fantázianév modellszámként",
    },
    # Nehézség: tört coll méret
    {
        "id": 9,
        "query": "3/4 colos sárgaréz szféragömb",
        "expected": {"brand": None, "product_name": "szféragömb",
                     "model_number": None, "color": ["sárgaréz", None], "size": [0.75], "unit": ["col", "coll"]},
        "difficulty": "Tört coll méret",
    },
    # Nehézség: nagybetűs márka + modellszám
    {
        "id": 10,
        "query": "HILTI TE 60-ATC fúrókalapács",
        "expected": {"brand": "HILTI", "product_name": "fúrókalapács",
                     "model_number": "TE 60-ATC", "color": None, "size": None, "unit": None},
        "difficulty": "Nagybetűs márka + modellszám",
    },
    # Nehézség: márka nélkül
    {
        "id": 11,
        "query": "OSB lap 18mm",
        "expected": {"brand": None, "product_name": "OSB lap",
                     "model_number": None, "color": None, "size": [18], "unit": "mm"},
        "difficulty": "Márka nélkül",
    },
    # Nehézség: db egység + mm
    {
        "id": 12,
        "query": "12.5 mm-es gipszkarton 1 db",
        "expected": {"brand": None, "product_name": "gipszkarton",
                     "model_number": None, "color": None, "size": [12.5], "unit": "mm"},
        "difficulty": "Db egység + mm",
    },
    # Nehézség: összetett márkanév
    {
        "id": 13,
        "query": "Dyckerhoff fehér portland cement 25kg",
        "expected": {"brand": "Dyckerhoff", "product_name": "portland cement",
                     "model_number": None, "color": "fehér", "size": [25], "unit": "kg"},
        "difficulty": "Összetett márkanév + szín",
    },
    # Nehézség: szám melléknévként (ragozva)
    {
        "id": 14,
        "query": "125-ös vágókorong 1mm",
        "expected": {"brand": None, "product_name": "vágókorong",
                     "model_number": None, "color": None, "size": [125.0, 1.0], "unit": "mm"},
        "difficulty": "Szám ragozva mint melléknév",
    },
    # Nehézség: ragozott márkanév
    {
        "id": 15,
        "query": "Boscht szögbelövő pisztoly",
        "expected": {"brand": "Bosch", "product_name": "szögbelövő pisztoly",
                     "model_number": None, "color": None, "size": None, "unit": None},
        "difficulty": "Ragozott márkanév (tárgyeset)",
    },
]


# ──────────────────────────────────────────────────────────────────────────────
# 2. DeepSeek API Hívás (JSON Mód kikényszerítésével)
# ──────────────────────────────────────────────────────────────────────────────

def _call_deepseek_api(raw_text: str) -> str:
    """HTTP hívás a DeepSeek API-hoz, JSON mód kikényszerítésével."""
    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": raw_text},
        ],
        # EZ A LEGFONTOSABB: A DeepSeek garantálja, hogy a kimenet parse-olható JSON lesz.
        "response_format": {"type": "json_object"},
        "temperature": 0.0, # 0.0 a determinisztikus, tényszerű kinyeréshez
        "stream": False
    }
    
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json"
    }

    for attempt in range(3):
        try:
            response = requests.post(
                f"{DEEPSEEK_BASE_URL}/chat/completions",
                json=payload,
                headers=headers,
                timeout=60,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            if attempt < 2:
                print(f"⚠️ Hálózati hiba (Timeout/ConnectionError). Újrapróbálkozás {attempt + 1}/3... ({e})")
                time.sleep(2)
            else:
                print(f"❌ Végleges hálózati hiba a DeepSeek API-nál 3 próbálkozás után: {e}")
                raise

# ──────────────────────────────────────────────────────────────────────────────
# 3. Post-Processing: Tisztítás és Típus-kényszerítés
# ──────────────────────────────────────────────────────────────────────────────

def _safe_parse_json(raw: str) -> dict:
    """Brutálisan megtisztítja a szöveget az esetleges markdown szemetetől."""
    cleaned = raw.strip()
    cleaned = re.sub(r'^```(?:json)?\s*', '', cleaned, flags=re.IGNORECASE | re.MULTILINE)
    cleaned = re.sub(r'\s*```$', '', cleaned, flags=re.MULTILINE)
    
    try:
        return json.loads(cleaned.strip())
    except json.JSONDecodeError:
        # Fallback: Keresd meg a { ... } blokkot
        match = re.search(r'\{.*\}', cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        print(f"⚠️ KRITIKUS Hiba: Az LLM nem JSON-t adott vissza. Bemenet: {raw}")
        return {}

def _enforce_types(data: Dict[str, Any]) -> Dict[str, Any]:
    """Biztosítja a szigorú típusokat, ahogy a dokumentáció előírja."""
    enforced = {
        "brand": None,
        "product_name": None,
        "model_number": None,
        "color": None,
        "size": None,
        "unit": None
    }
    enforced.update({k: v for k, v in data.items() if k in enforced})

    # Stringek tisztítása (üres string helyett null legyen)
    for key in ["brand", "product_name", "model_number", "color", "unit"]:
        if isinstance(enforced[key], str):
            val = enforced[key].strip()
            enforced[key] = val if val else None

    # Méret típus-kényszerítése (KÖTELEZŐEN LISTA)
    raw_size = enforced.get("size")
    if raw_size is not None:
        if isinstance(raw_size, (int, float)):
            enforced["size"] = [float(raw_size)]
        elif isinstance(raw_size, list):
            try:
                # Kiszűrjük az esetleges null értékeket a listából és floattá alakítjuk
                parsed_list = [float(x) for x in raw_size if x is not None]
                enforced["size"] = parsed_list if parsed_list else None
            except (ValueError, TypeError):
                enforced["size"] = None
        else:
            enforced["size"] = None

    return enforced


# ──────────────────────────────────────────────────────────────────────────────
# 4. Fő Kinyerő Függvény (Exportált API a Batch Tesztelőhöz)
# ──────────────────────────────────────────────────────────────────────────────

def extract_query_params(raw_text: str) -> Dict[str, Any]:
    """
    A fő belépési pont. Végrehajtja az LLM kinyerést és a post-processinget.
    """
    try:
        raw_output = _call_deepseek_api(raw_text)
        parsed_json = _safe_parse_json(raw_output)
        normalized = _enforce_types(parsed_json)
        return normalized
    except Exception as e:
        print(f"❌ Extractor hiba történt a '{raw_text}' lekérdezésnél: {str(e)}")
        # Hiba esetén biztonságos üres választ adunk
        return {"brand": None, "product_name": None, "model_number": None, "color": None, "size": None, "unit": None}


# ──────────────────────────────────────────────────────────────────────────────
# Pontszámítás
# ──────────────────────────────────────────────────────────────────────────────

SCORED_FIELDS = ["brand", "product_name", "model_number", "color", "unit"]


def _score_result(expected: dict, actual: dict) -> tuple[int, int, list[str]]:
    """
    Összehasonlítja az elvárt és a kapott JSON-t.
    Visszaad: (helyes_mezők, összes_mező, hibák_listája)
    """
    correct = 0
    errors = []

    for field in SCORED_FIELDS:
        exp_val = expected.get(field)
        act_val = actual.get(field)

        if isinstance(exp_val, list):
            # Ha egy lista a megengedett értékek halmaza (pl. ["col", "coll"])
            act_norm = act_val.lower().strip() if isinstance(act_val, str) else act_val
            if act_val in exp_val or (isinstance(act_val, str) and any(str(v).lower().strip() == act_norm for v in exp_val if isinstance(v, str))):
                correct += 1
            else:
                errors.append(f"{field}: várt={exp_val} kapott='{act_val}'")
        else:
            exp_norm = exp_val.lower().strip() if isinstance(exp_val, str) else exp_val
            act_norm = act_val.lower().strip() if isinstance(act_val, str) else act_val

            if exp_norm == act_norm:
                correct += 1
            else:
                errors.append(f"{field}: várt='{exp_val}' kapott='{act_val}'")

    # Méret külön (tolerancia nélkül)
    exp_size = expected.get("size")
    act_size = actual.get("size")
    if exp_size == act_size:
        correct += 1
    else:
        errors.append(f"size: várt={exp_size} kapott={act_size}")

    return correct, len(SCORED_FIELDS) + 1, errors


# ──────────────────────────────────────────────────────────────────────────────
# Fő futtatás
# ──────────────────────────────────────────────────────────────────────────────

def run_tests() -> None:
    """
    Futtatja a 15 tesztesetet a Gemini API-n, logolja az eredményeket,
    és összefoglalót ad a teljesítményről.
    """
    if not DEEPSEEK_API_KEY:
        print("❌ DEEPSEEK_API_KEY nincs beállítva a .env fájlban!")
        return
        
    print("\n" + "═" * 65)
    print(f"  🧪 DeepSeek Extractor Teszt – {DEEPSEEK_MODEL}")
    print(f"  Időpont: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("═" * 65)

    total_correct = 0
    total_fields = 0
    total_latency = 0.0
    results_log = []

    for tc in TEST_CASES:
        print(f"\n[{tc['id']:02d}] {tc['difficulty']}")
        print(f"     Query: \"{tc['query']}\"")

        try:
            start = time.time()
            raw = _call_deepseek_api(tc["query"])
            latency = time.time() - start
            
            parsed_json = _safe_parse_json(raw)
            parsed = _enforce_types(parsed_json)
            correct, total, errors = _score_result(tc["expected"], parsed)

            total_correct += correct
            total_fields  += total
            total_latency += latency

            score_pct = correct * 100 // total
            status = "✅" if score_pct == 100 else ("⚠️ " if score_pct >= 70 else "❌")

            print(f"     {status} Pontszám: {correct}/{total} ({score_pct}%)  |  Latencia: {latency:.2f}s")
            if errors:
                for e in errors:
                    print(f"        ⤷ {e}")

            results_log.append({
                "id": tc["id"],
                "difficulty": tc["difficulty"],
                "query": tc["query"],
                "score": f"{correct}/{total}",
                "score_pct": score_pct,
                "latency_s": round(latency, 2),
                "errors": errors,
                "raw_output": parsed,
            })

        except Exception as exc:
            print(f"     ❌ Hiba: {exc}")
            results_log.append({
                "id": tc["id"], "difficulty": tc["difficulty"],
                "query": tc["query"], "score": "0/0",
                "score_pct": 0, "latency_s": 0, "errors": [str(exc)],
                "raw_output": {},
            })

    # ── Összefoglaló ──────────────────────────────────────────────────────────
    overall_pct = total_correct * 100 // total_fields if total_fields > 0 else 0
    avg_latency = total_latency / len(TEST_CASES)

    print("\n" + "═" * 65)
    print(f"  📊 ÖSSZEFOGLALÓ – {DEEPSEEK_MODEL}")
    print(f"     Összes pontszám : {total_correct}/{total_fields} ({overall_pct}%)")
    print(f"     Átlag latencia  : {avg_latency:.2f}s / kérés")
    print(f"     Tesztesetek     : {len(TEST_CASES)} db")

    # Legjobb és legrosszabb esetek
    sorted_res = sorted(results_log, key=lambda x: x["score_pct"])
    print(f"\n  🔴 Legjobb 3 problémás eset:")
    for r in sorted_res[:3]:
        print(f"     [{r['id']:02d}] {r['difficulty']} – {r['score']} ({r['score_pct']}%)")
    print(f"\n  🟢 Legjobb 3 teljesítmény:")
    for r in sorted_res[-3:]:
        print(f"     [{r['id']:02d}] {r['difficulty']} – {r['score']} ({r['score_pct']}%)")
    print("═" * 65)

    # JSON log mentése
    log_path = f"deepseek_test_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump({
            "model": DEEPSEEK_MODEL,
            "timestamp": datetime.now().isoformat(),
            "overall_score_pct": overall_pct,
            "avg_latency_s": round(avg_latency, 2),
            "results": results_log,
        }, f, ensure_ascii=False, indent=2)
    print(f"\n💾 Részletes log mentve: {log_path}\n")


if __name__ == "__main__":
    run_tests()
