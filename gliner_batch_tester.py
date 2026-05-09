"""
gliner_batch_tester.py – Tömeges Tesztelő modul (GLiNER NER backend)

A batch_tester_deepseek.py GLiNER-es párja. Ugyanazt a pipeline-t futtatja
(normalizer → search_engine_gliner), de az LLM kinyerés helyett a
GLiNER NER API-t használja (extractor_gliner.py).

Beolvas egy test_queries.xlsx fájlt (2 oszlop: Terméknév, Forgalmazó),
lefuttatja a teljes pipeline-t minden sorra, majd exportálja az eredményeket
results_gliner_batch_<timestamp>.xlsx-be.

A kimeneti Excel tartalmaz egy összehasonlítási oszlopot is (Gliner_vs_DeepSeek),
ha a DeepSeek eredményfájl is elérhető (opcionális).

Használat:
    python gliner_batch_tester.py

    # Saját input/output fájlnévvel:
    python gliner_batch_tester.py --input sajat_lista.xlsx --output saját_eredmeny.xlsx

    # GLiNER URL felülbírálása:
    python gliner_batch_tester.py --gliner-url https://xxxx-yyyy.ngrok-free.app
"""

from __future__ import annotations

import argparse
import datetime
import json
import time

import pandas as pd
from tqdm import tqdm

# ── GLiNER extractor importja ─────────────────────────────────────────────────
from extractor_gliner import extract_query_params_gliner
# ─────────────────────────────────────────────────────────────────────────────

from normalizer import normalize_query
from search_engine import get_model
from search_engine_gliner import run_search_gliner   # GLiNER-specifikus motor


# ──────────────────────────────────────────────────────────────────────────────
# Konfiguráció
# ──────────────────────────────────────────────────────────────────────────────

INPUT_FILE  = "test_queries.xlsx"
OUTPUT_FILE = "results_gliner_batch.xlsx"

RETRY_WAIT_SECONDS = 3
MAX_RETRIES        = 3


# ──────────────────────────────────────────────────────────────────────────────
# Segédfüggvények
# ──────────────────────────────────────────────────────────────────────────────

def _load_input(path: str) -> pd.DataFrame:
    """
    Betölti a bemeneti Excel fájlt.
    Fejléc-alapú felismerés: Terméknév + Forgalmazó oszlopokat keresi.
    Ha nem talál, az első két oszlopot veszi.
    """
    df = pd.read_excel(path, engine="openpyxl")

    col_map: dict[str, str] = {}
    for col in df.columns:
        col_lower = str(col).strip().lower()
        if "terméknév" in col_lower or "termek" in col_lower or "termék" in col_lower:
            col_map["Terméknév"] = col
        elif "forgalmazó" in col_lower or "forgalmazo" in col_lower:
            col_map["Forgalmazó"] = col

    if "Terméknév" not in col_map:
        col_map["Terméknév"] = df.columns[0]
    if "Forgalmazó" not in col_map and len(df.columns) > 1:
        col_map["Forgalmazó"] = df.columns[1]

    result = pd.DataFrame()
    result["Terméknév"]  = df[col_map["Terméknév"]].fillna("").astype(str).str.strip()
    result["Forgalmazó"] = (
        df[col_map["Forgalmazó"]].fillna("").astype(str).str.strip()
        if "Forgalmazó" in col_map else ""
    )
    return result


def _build_query(termek: str) -> str:
    """A keresési szöveg = csak a Terméknév (forgalmazó nem kerül bele)."""
    return termek.strip()


def _process_row(query_text: str) -> dict:
    """
    Egy sor teljes feldolgozása:
    GLiNER extractor → normalizer → search_engine_gliner

    Retry logika: hálózati hiba (connection error, timeout) esetén
    RETRY_WAIT_SECONDS másodpercet vár, majd újra próbál (MAX_RETRIES-ig).
    """
    extracted  = None
    normalized = None
    results    = []

    # ── GLiNER kinyerés (retry-val) ───────────────────────────────────────────
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            extracted = extract_query_params_gliner(query_text)
            break
        except Exception as exc:
            err_str = str(exc)
            is_retryable = any(kw in err_str.lower() for kw in (
                "connection", "timeout", "timed out", "ngrok", "502", "503", "504"
            ))
            if is_retryable and attempt < MAX_RETRIES:
                print(f"\n   ⏳ GLiNER hiba ({attempt}/{MAX_RETRIES}): {exc}. Újrapróbálás {RETRY_WAIT_SECONDS}s múlva...")
                time.sleep(RETRY_WAIT_SECONDS)
            else:
                return {
                    "error":      f"GLiNER hiba ({attempt}. próba): {exc}",
                    "extracted":  None,
                    "normalized": None,
                    "results":    [],
                }

    # ── Normalizálás ──────────────────────────────────────────────────────────
    normalized = normalize_query(extracted)

    # ── Vektoros keresés + GLiNER Státusz Gép ────────────────────────────────
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            results = run_search_gliner(query_text, normalized)
            break
        except Exception as exc:
            err_str = str(exc)
            is_timeout = "timeout" in err_str.lower() or "timed out" in err_str.lower()
            if is_timeout and attempt < MAX_RETRIES:
                time.sleep(RETRY_WAIT_SECONDS)
            else:
                return {
                    "error":      f"Keresési hiba ({attempt}. próba): {exc}",
                    "extracted":  extracted,
                    "normalized": normalized,
                    "results":    [],
                }

    return {
        "error":      None,
        "extracted":  extracted,
        "normalized": normalized,
        "results":    results,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Eredmény sor összeállítása
# ──────────────────────────────────────────────────────────────────────────────

def _build_output_row(
    termek: str,
    forgalmazo: str,
    query_text: str,
    processed: dict,
) -> dict:
    """
    Az output Excel egy sorát állítja össze a feldolgozás eredményéből.

    Tartalmazza a GLiNER-specifikus mezőket is (GLiNER_Unit_Valid),
    hogy nyomon követhető legyen, mikor volt érvényes a kinyert egység.
    """
    extracted  = processed.get("extracted")  or {}
    normalized = processed.get("normalized") or {}
    results    = processed.get("results")    or []
    error      = processed.get("error")

    # Top1 találat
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

    # GLiNER-specifikus diagnosztikai mezők
    gliner_brand   = extracted.get("brand")        or ""
    gliner_product = extracted.get("product_name") or ""
    gliner_model   = extracted.get("model_number") or ""
    gliner_unit_raw = extracted.get("unit")        or ""
    gliner_size    = normalized.get("size")        or []
    gliner_base_unit = normalized.get("base_unit") or ""

    # Volt-e érvényes egység? (a search_engine_gliner whitelist alapján)
    from search_engine_gliner import _is_valid_unit
    unit_valid = "✓" if _is_valid_unit(gliner_base_unit) else "✗"

    return {
        "Input_Terméknév":   termek,
        "Input_Forgalmazó":  forgalmazo,
        "Query_Sent":        query_text,
        # GLiNER kinyerési eredmény (diagnosztika)
        "GLiNER_Brand":      gliner_brand,
        "GLiNER_Product":    gliner_product,
        "GLiNER_Model":      gliner_model,
        "GLiNER_Unit_Raw":   gliner_unit_raw,     # Az API által kapott nyers egység
        "GLiNER_Unit_Valid": unit_valid,           # ✓ ha whitelist-en van, ✗ ha nem
        "GLiNER_Size":       str(gliner_size) if gliner_size else "",
        "GLiNER_BaseUnit":   gliner_base_unit,
        # Keresési eredmény
        "Top1_Status":       top1_status,
        "Top1_Score":        top1_score,
        "Top1_ID":           top1_id,
        "Top1_Name":         top1_name,
        "Top1_Reason":       top1_reason,
        # Teljes JSON (fejlesztési célra)
        "Extracted_JSON":    json.dumps(extracted, ensure_ascii=False) if extracted else "",
    }


# ──────────────────────────────────────────────────────────────────────────────
# Fő batch futtatás
# ──────────────────────────────────────────────────────────────────────────────

def run_batch(
    input_path:  str = INPUT_FILE,
    output_path: str = OUTPUT_FILE,
) -> None:
    """
    Teljes GLiNER batch pipeline:
    1. Excel beolvasás
    2. Embedding modell előtöltése
    3. Soronkénti feldolgozás (tqdm progress bar)
    4. Output Excel írás (időbélyeges fájlnévvel)
    5. Összesítő statisztika
    """
    import extractor_gliner as gliner_mod

    print("\n" + "═" * 60)
    print("  ⚙️  Indul a GLiNER Batch Tesztelés...")
    print(f"  🔗  GLiNER URL: {gliner_mod.GLINER_URL}")
    print("═" * 60)

    # 1. Bemenet betöltése
    print(f"\n⏳ Bemenet betöltése: '{input_path}'...")
    try:
        df_input = _load_input(input_path)
    except FileNotFoundError:
        print(f"❌ Fájl nem található: '{input_path}'")
        print("   Hozd létre a fájlt a projekt mappájában, majd futtasd újra.\n")
        return
    except Exception as exc:
        print(f"❌ Beolvasási hiba: {exc}\n")
        return

    total = len(df_input)
    print(f"   ✓ {total} sor betöltve.")

    # 2. Embedding modell előtöltése
    print("\n⏳ Embedding modell előtöltése...")
    get_model()
    print("   ✓ Modell kész.")

    # 3. GLiNER API elérhetőség ellenőrzése
    print(f"\n⏳ GLiNER API ellenőrzése ({gliner_mod.GLINER_URL})...")
    try:
        test_result = extract_query_params_gliner("teszt")
        print("   ✓ GLiNER API elérhető.")
    except Exception as exc:
        print(f"   ❌ GLiNER API nem elérhető: {exc}")
        print("   Ellenőrizd az ngrok URL-t és a GLiNER szerver állapotát!\n")
        return

    # 4. Soronkénti feldolgozás
    print(f"\n⏳ Feldolgozás indítása ({total} termék)...\n")
    output_rows = []

    output_columns = [
        "Input_Terméknév",
        "Input_Forgalmazó",
        "Query_Sent",
        "GLiNER_Brand",
        "GLiNER_Product",
        "GLiNER_Model",
        "GLiNER_Unit_Raw",
        "GLiNER_Unit_Valid",
        "GLiNER_Size",
        "GLiNER_BaseUnit",
        "Top1_Status",
        "Top1_Score",
        "Top1_ID",
        "Top1_Name",
        "Top1_Reason",
        "Extracted_JSON",
    ]

    for _, row in tqdm(df_input.iterrows(), total=total, desc="GLiNER Batch", unit="sor"):
        termek     = str(row["Terméknév"]).strip()
        forgalmazo = str(row["Forgalmazó"]).strip()

        query_text = _build_query(termek)
        processed  = _process_row(query_text)
        out_row    = _build_output_row(termek, forgalmazo, query_text, processed)

        output_rows.append(out_row)

    # 5. Output Excel mentése (időbélyeges fájlnévvel)
    timestamp  = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    base, ext  = output_path.rsplit(".", 1)
    final_path = f"{base}_{timestamp}.{ext}"

    print(f"\n⏳ Eredmények exportálása: '{final_path}'...")
    df_output = pd.DataFrame(output_rows, columns=output_columns)

    try:
        df_output.to_excel(final_path, index=False, engine="openpyxl")
        print(f"   ✓ {len(df_output)} sor exportálva → '{final_path}'")
    except PermissionError:
        print(f"❌ Nem sikerült írni: '{final_path}'")
        print("   Valószínűleg egy korábbi eredményfájl nyitva van Excelben.")
        print("   Zárd be az Excel fájlt, majd futtasd újra!\n")
        return

    # 6. Összesítő statisztika
    match_count    = (df_output["Top1_Status"] == "MATCH").sum()
    variacio_count = (df_output["Top1_Status"] == "VARIÁCIÓ").sum()
    nem_match      = (df_output["Top1_Status"] == "NEM MATCH").sum()
    hiba_count     = (df_output["Top1_Status"] == "HIBA").sum()
    unit_invalid   = (df_output["GLiNER_Unit_Valid"] == "✗").sum()
    unit_valid_ct  = (df_output["GLiNER_Unit_Valid"] == "✓").sum()

    print("\n" + "─" * 60)
    print("📊 GLiNER Batch Összesítő:")
    print(f"   ✅ MATCH    : {match_count:>5} db")
    print(f"   🔄 VARIÁCIÓ : {variacio_count:>5} db")
    print(f"   ❌ NEM MATCH: {nem_match:>5} db")
    if hiba_count:
        print(f"   ⚠️  HIBA     : {hiba_count:>5} db")
    print("─" * 40)
    print(f"   📐 Érvényes egység   : {unit_valid_ct:>5} db")
    print(f"   ⚠️  Érvénytelen egység: {unit_invalid:>5} db  (szín/anyag került unit-ba)")
    print("─" * 60)
    print(f"\n✅ GLiNER Batch kész! Eredmény: '{final_path}'\n")


# ──────────────────────────────────────────────────────────────────────────────
# CLI belépőpont (opcionális argumentumok)
# ──────────────────────────────────────────────────────────────────────────────

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="GLiNER alapú batch tesztelő a TZPNF matching pipeline-hoz.",
    )
    parser.add_argument(
        "--input",
        default=INPUT_FILE,
        help=f"Bemeneti Excel fájl (alapért.: {INPUT_FILE})",
    )
    parser.add_argument(
        "--output",
        default=OUTPUT_FILE,
        help=f"Kimeneti Excel fájl (alapért.: {OUTPUT_FILE})",
    )
    parser.add_argument(
        "--gliner-url",
        default=None,
        help="GLiNER API URL felülbírálása (pl. https://xxxx.ngrok-free.app)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()

    # GLiNER URL felülbírálás CLI argumentumból
    if args.gliner_url:
        import extractor_gliner
        extractor_gliner.GLINER_URL = args.gliner_url.rstrip("/")
        print(f"   GLiNER URL átírva: {extractor_gliner.GLINER_URL}")

    run_batch(
        input_path=args.input,
        output_path=args.output,
    )
