"""
ingest.py – Fázis 1: Adatbázis Ingeszció (Hybrid Search támogatással)

Betölti a tzpnf_db.csv-t, normalizálja a méreteket, vektorizálja
a terméknevet BGE-M3-mal (dense), és opcionálisan BM25 sparse
vektorokat is generál Hybrid Search számára.

Megjegyzés a Hybrid Search-hez:
    pip install fastembed
    Ingeszció után: HYBRID_SEARCH_ENABLED = True a config.py-ban.
"""

import re
import pandas as pd
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct,
    SparseVectorParams, SparseIndexParams, SparseVector,
)
from sentence_transformers import SentenceTransformer

from config import (
    CSV_PATH, CSV_ENCODING, QDRANT_PATH, QDRANT_COLLECTION_NAME,
    EMBEDDING_MODEL, VECTOR_SIZE, UNIT_MULTIPLIERS, HYBRID_SEARCH_ENABLED,
)


def load_csv(path: str = CSV_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, encoding=CSV_ENCODING)
    df = df.fillna("")
    print(f"   Oszlopok: {list(df.columns)}")
    return df


def parse_packaging(packaging_val, unit_str: str) -> tuple[list[float], str]:
    packaging_str = str(packaging_val).strip()
    if not packaging_str:
        unit_lower = str(unit_str).strip().lower()
        unit_info = UNIT_MULTIPLIERS.get(unit_lower)
        return [], unit_info["base"] if unit_info else unit_lower

    parts = re.split(r'[xX×]', packaging_str)
    try:
        values = [float(p.strip().replace(",", ".")) for p in parts if p.strip()]
    except ValueError:
        unit_lower = str(unit_str).strip().lower()
        unit_info = UNIT_MULTIPLIERS.get(unit_lower)
        return [], unit_info["base"] if unit_info else unit_lower

    unit_lower = str(unit_str).strip().lower()
    unit_info = UNIT_MULTIPLIERS.get(unit_lower)
    if unit_info:
        normalized = sorted([v * unit_info["multiplier"] for v in values])
        return normalized, unit_info["base"]
    return sorted(values), unit_lower


def build_payload(row: pd.Series) -> dict:
    normalized_size, base_unit = parse_packaging(
        row.get("packaging", ""), row.get("unit", "")
    )
    color_val = str(row.get("color", "")).strip()
    return {
        "id":        str(row.get("id", "")),
        "name":      str(row.get("name", "")),
        "brand":     str(row.get("manufacturer", "")),
        "color":     color_val if color_val else None,
        "size":      normalized_size,
        "base_unit": base_unit,
        "url":       str(row.get("url", "")),
    }


def run_ingestion(csv_path: str = CSV_PATH) -> None:
    """
    Teljes ingeszciós pipeline.
    Ha HYBRID_SEARCH_ENABLED=True és fastembed telepítve: Dense + Sparse.
    Különben: csak Dense mód.
    """
    print("\n" + "═" * 55)
    print("  ⚙️  TZPNF Adatbázis Ingeszció indítása")
    mód = "Hybrid (Dense+Sparse/BM25)" if HYBRID_SEARCH_ENABLED else "Dense Only"
    print(f"  Mód: {mód}")
    print("═" * 55)

    print(f"\n⏳ [1/5] CSV betöltése...")
    df = load_csv(csv_path)
    print(f"   ✓ {len(df)} termék beolvasva.")

    print(f"\n⏳ [2/5] Dense embedding modell betöltése ({EMBEDDING_MODEL})...")
    dense_model = SentenceTransformer(EMBEDDING_MODEL)
    print("   ✓ Dense modell kész.")

    sparse_model = None
    if HYBRID_SEARCH_ENABLED:
        print("\n⏳ [3/5] Sparse (BM25) modell betöltése...")
        try:
            from fastembed import SparseTextEmbedding
            sparse_model = SparseTextEmbedding(model_name="Qdrant/bm25")
            print("   ✓ Sparse modell kész.")
        except ImportError:
            print("   ⚠️  fastembed nincs telepítve → Dense módra visszaállás.")
            print("      pip install fastembed")
    else:
        print("\n⏭️  [3/5] Sparse mód kihagyva (HYBRID_SEARCH_ENABLED=False).")

    names = df["name"].tolist()
    print(f"\n⏳ [4/5] Dense vektorok generálása ({len(names)} termékhez)...")
    dense_vectors = dense_model.encode(
        names, batch_size=32, show_progress_bar=True, normalize_embeddings=True,
    )
    print("   ✓ Dense vektorok kész.")

    sparse_vectors = None
    if sparse_model is not None:
        print(f"   Sparse vektorok generálása...")
        sparse_vectors = list(sparse_model.embed(names))
        print("   ✓ Sparse vektorok kész.")

    print(f"\n⏳ [5/5] Qdrant inicializálása...")
    client = QdrantClient(path=QDRANT_PATH)

    existing = [c.name for c in client.get_collections().collections]
    if QDRANT_COLLECTION_NAME in existing:
        client.delete_collection(QDRANT_COLLECTION_NAME)
        print(f"   ♻️  Régi kollekció törölve.")

    if sparse_vectors is not None:
        client.create_collection(
            collection_name=QDRANT_COLLECTION_NAME,
            vectors_config={"dense": VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)},
            sparse_vectors_config={"sparse": SparseVectorParams(index=SparseIndexParams(on_disk=False))},
        )
        print(f"   ✓ Hybrid kollekció létrehozva (dense + sparse).")
    else:
        client.create_collection(
            collection_name=QDRANT_COLLECTION_NAME,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )
        print(f"   ✓ Dense kollekció létrehozva.")

    UPLOAD_BATCH = 512
    total = len(df)
    points = []

    for i, (_, row) in enumerate(df.iterrows()):
        payload = build_payload(row)
        if sparse_vectors is not None:
            sv = sparse_vectors[i]
            point = PointStruct(
                id=i,
                vector={
                    "dense": dense_vectors[i].tolist(),
                    "sparse": SparseVector(
                        indices=sv.indices.tolist(),
                        values=sv.values.tolist(),
                    ),
                },
                payload=payload,
            )
        else:
            point = PointStruct(
                id=i, vector=dense_vectors[i].tolist(), payload=payload,
            )
        points.append(point)

        if len(points) >= UPLOAD_BATCH:
            client.upsert(collection_name=QDRANT_COLLECTION_NAME, points=points)
            print(f"   Feltöltés: {i+1}/{total} ({(i+1)*100//total}%)", end="\r")
            points = []

    if points:
        client.upsert(collection_name=QDRANT_COLLECTION_NAME, points=points)

    print(f"\n   ✓ {total} termék sikeresen feltöltve.")
    if sparse_vectors is not None:
        print("\n💡 Állítsd HYBRID_SEARCH_ENABLED = True értékre a config.py-ban!")
    print("\n✅ Ingeszció befejezve!\n")


if __name__ == "__main__":
    run_ingestion()
