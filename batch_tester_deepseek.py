"""
batch_tester_deepseek.py – Tömeges Tesztelő modul (DeepSeek v4 Flash backend)

A batch_tester.py A/B tesztelő párja. Ugyanazt a pipeline-t futtatja
(normalizer → search_engine), de az LLM kinyeréshez a DeepSeek API-t
használja (test_deepseek_v4_extractor.py → extract_query_params).

Beolvas egy test_queries.xlsx fájlt (2 oszlop: Terméknév, Forgalmazó),
lefuttatja a teljes RAG + Státusz Gép pipeline-t minden sorra,
majd exportálja az eredményeket results_deepseek_batch_<timestamp>.xlsx-be.

Használat:
    C:\\Users\\kvasz\\anaconda3\\python.exe batch_tester_deepseek.py
"""

import time
import json
import datetime

import pandas as pd
from tqdm import tqdm

# ── A/B teszt: DeepSeek kinyerő importja ─────────────────────────────────────
from test_deepseek_v4_extractor import extract_query_params
# ─────────────────────────────────────────────────────────────────────────────

from normalizer import normalize_query
from search_engine import run_search, get_model

# ──────────────────────────────────────────────────────────────────────────────
# Konfiguráció
# ──────────────────────────────────────────────────────────────────────────────

INPUT_FILE  = "test_queries.xlsx"
OUTPUT_FILE = "results_deepseek_batch.xlsx"   # DeepSeek-specifikus kimeneti fájlnév

RETRY_WAIT_SECONDS = 3   # Várakozás API hiba (429 / timeout) esetén
MAX_RETRIES        = 3   # Maximális újrapróbálkozások száma


# ──────────────────────────────────────────────────────────────────────────────
# Segédfüggvények
# ──────────────────────────────────────────────────────────────────────────────

def _load_input(path: str) -> pd.DataFrame:
    """
    Betölti a bemeneti Excel fájlt.
    Az első oszlop a Terméknév, a második a Forgalmazó.
    Megpróbálja fejléc alapján megtalálni az oszlopokat,
    ha nem sikerül, index alapján olvassa be.
    """
    df = pd.read_excel(path, engine="openpyxl")

    # Fejléc-alapú felismerés (case-insensitive)
    col_map = {}
    for col in df.columns:
        col_lower = str(col).strip().lower()
        if "terméknév" in col_lower or "termek" in col_lower or "termék" in col_lower:
            col_map["Terméknév"] = col
        elif "forgalmazó" in col_lower or "forgalmazo" in col_lower:
            col_map["Forgalmazó"] = col

    # Ha nem talált fejlécet, az első két oszlopot veszi
    if "Terméknév" not in col_map:
        col_map["Terméknév"] = df.columns[0]
    if "Forgalmazó" not in col_map and len(df.columns) > 1:
        col_map["Forgalmazó"] = df.columns[1]

    # Normalizált DataFrame összeállítása
    result = pd.DataFrame()
    result["Terméknév"]  = df[col_map["Terméknév"]].fillna("").astype(str).str.strip()
    result["Forgalmazó"] = (
        df[col_map["Forgalmazó"]].fillna("").astype(str).str.strip()
        if "Forgalmazó" in col_map
        else ""
    )

    return result


def _build_query(termek: str) -> str:
    """
    A keresési szöveg kizárólag a Terméknév.
    A forgalmazó NEM kerül bele a query-be, mert az LLM márkaként értelmezi
    és kiszűrné a valódi gyártó termékeit (NEM MATCH).
    """
    return termek.strip()


def _process_row(query_text: str) -> dict:
    """
    Egy sort feldolgoz a teljes pipeline-on:
    DeepSeek extractor → normalizer → search_engine

    Retry logika: 429 (rate limit) vagy timeout esetén
    RETRY_WAIT_SECONDS másodpercet vár, majd újra próbál (MAX_RETRIES-ig).
    """
    extracted  = None
    normalized = None
    results    = []

    # ── LLM kinyerés (retry-val) ──────────────────────────────────────────────
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            extracted = extract_query_params(query_text)
            break
        except Exception as exc:
            err_str = str(exc)
            is_rate_limit = "429" in err_str or "rate limit" in err_str.lower()
            is_timeout    = "timeout" in err_str.lower() or "timed out" in err_str.lower()
            if (is_rate_limit or is_timeout) and attempt < MAX_RETRIES:
                time.sleep(RETRY_WAIT_SECONDS)
            else:
                # Nem újrapróbálható hiba, vagy elfogytak a kísérletek
                return {
                    "error": f"LLM hiba ({attempt}. próba): {exc}",
                    "extracted": None,
                    "normalized": None,
                    "results": [],
                }

    # ── Normalizálás ──────────────────────────────────────────────────────────
    normalized = normalize_query(extracted)

    # ── Vektoros keresés + Státusz Gép ───────────────────────────────────────
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            results = run_search(query_text, normalized)
            break
        except Exception as exc:
            err_str = str(exc)
            is_timeout = "timeout" in err_str.lower() or "timed out" in err_str.lower()
            if is_timeout and attempt < MAX_RETRIES:
                time.sleep(RETRY_WAIT_SECONDS)
            else:
                return {
                    "error": f"Keresési hiba ({attempt}. próba): {exc}",
                    "extracted": extracted,
                    "normalized": normalized,
                    "results": [],
                }

    return {
        "error": None,
        "extracted": extracted,
        "normalized": normalized,
        "results": results,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Eredmény kinyerése egy sorhoz
# ──────────────────────────────────────────────────────────────────────────────

def _build_output_row(
    termek: str,
    forgalmazo: str,
    query_text: str,
    processed: dict,
) -> dict:
    """
    Az output Excel egy sorát állítja össze a feldolgozás eredményéből.
    A 'query_text' az LLM-nek küldött szöveg (= csak Terméknév).
    A 'forgalmazó' csak referenciának kerül az outputba.
    """
    extracted = processed.get("extracted") or {}
    results   = processed.get("results")  or []
    error     = processed.get("error")

    # Top1 találat adatai (ha van egyáltalán találat)
    if results:
        top1         = results[0]
        top1_status  = top1.get("status",      "NEM MATCH")
        top1_score   = round(top1.get("final_score", 0.0), 4)
        top1_payload = top1.get("payload", {})
        top1_id      = top1_payload.get("id",   "")
        top1_name    = top1_payload.get("name", "")
        top1_reason  = top1.get("reason", "")
    else:
        top1_status = "NEM MATCH" if not error else "HIBA"
        top1_score  = 0.0
        top1_id     = ""
        top1_name   = ""
        top1_reason = error or "Nincs találat"

    return {
        "Input_Terméknév":  termek,
        "Input_Forgalmazó": forgalmazo,
        "Query_Sent":        query_text,
        "Extracted_JSON":   json.dumps(extracted, ensure_ascii=False) if extracted else "",
        "Top1_Status":      top1_status,
        "Top1_Score":       top1_score,
        "Top1_ID":          top1_id,
        "Top1_Name":        top1_name,
        "Top1_Reason":      top1_reason,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Fő batch futtatás
# ──────────────────────────────────────────────────────────────────────────────

def run_batch(input_path: str = INPUT_FILE, output_path: str = OUTPUT_FILE) -> None:
    """
    Teljes batch pipeline (DeepSeek backend):
    1. Excel beolvasás
    2. Embedding modell előtöltése
    3. Soronkénti feldolgozás (tqdm progress bar)
    4. Output Excel írás
    """
    print("\n" + "═" * 60)
    print("  ⚙️  Indul a DEEPSEEK Batch Tesztelés...")
    print("  📡  Modell: DeepSeek v4 Flash (API)")
    print("═" * 60)

    # 1. Bemenet betöltése
    print(f"\n⏳ Bemenet betöltése: '{input_path}'...")
    try:
        df_input = _load_input(input_path)
    except FileNotFoundError:
        print(f"❌ Fájl nem található: '{input_path}'")
        print("   Hozd létre a fájlt a projekt mappájában és futtasd újra.\n")
        return
    except Exception as exc:
        print(f"❌ Beolvasási hiba: {exc}\n")
        return

    total = len(df_input)
    print(f"   ✓ {total} sor betöltve.")

    # 2. Embedding modell előtöltése (hogy ne lassítson az első sornál)
    print("\n⏳ Embedding modell előtöltése...")
    get_model()
    print("   ✓ Modell kész.")

    # 3. Soronkénti feldolgozás
    print(f"\n⏳ Feldolgozás indítása ({total} termék)...\n")
    output_rows = []

    for _, row in tqdm(df_input.iterrows(), total=total, desc="DeepSeek Batch", unit="sor"):
        termek     = str(row["Terméknév"]).strip()
        forgalmazo = str(row["Forgalmazó"]).strip()

        query_text = _build_query(termek)
        processed  = _process_row(query_text)
        out_row    = _build_output_row(termek, forgalmazo, query_text, processed)

        output_rows.append(out_row)

    # Időbélyeges fájlnév generálása (elkerüli az Excel-zár problémát)
    timestamp   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    base, ext   = output_path.rsplit(".", 1)
    final_path  = f"{base}_{timestamp}.{ext}"

    print(f"\n⏳ Eredmények exportálása: '{final_path}'...")
    df_output = pd.DataFrame(output_rows, columns=[
        "Input_Terméknév",
        "Input_Forgalmazó",
        "Query_Sent",        # Csak a Terméknév kerül a keresőbe
        "Extracted_JSON",
        "Top1_Status",
        "Top1_Score",
        "Top1_ID",
        "Top1_Name",
        "Top1_Reason",
    ])
    try:
        df_output.to_excel(final_path, index=False, engine="openpyxl")
        print(f"   ✓ {len(df_output)} sor exportálva → '{final_path}'")
    except PermissionError:
        print(f"❌ Nem sikerült írni: '{final_path}'")
        print("   Valószínűleg egy korábbi eredményfájl nyitva van Excelben.")
        print("   Zárd be az Excel fájlt, majd futtasd újra a scriptet!\n")
        return


    # Összesítő statisztika
    match_count    = (df_output["Top1_Status"] == "MATCH").sum()
    variacio_count = (df_output["Top1_Status"] == "VARIÁCIÓ").sum()
    nem_match      = (df_output["Top1_Status"] == "NEM MATCH").sum()
    hiba_count     = (df_output["Top1_Status"] == "HIBA").sum()

    print("\n" + "─" * 60)
    print("📊 DeepSeek Batch Összesítő:")
    print(f"   ✅ MATCH    : {match_count:>5} db")
    print(f"   🔄 VARIÁCIÓ : {variacio_count:>5} db")
    print(f"   ❌ NEM MATCH: {nem_match:>5} db")
    if hiba_count:
        print(f"   ⚠️  HIBA     : {hiba_count:>5} db")
    print("─" * 60)
    print(f"\n✅ DeepSeek Batch kész! Eredmény: '{final_path}'\n")


# ──────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    run_batch()
