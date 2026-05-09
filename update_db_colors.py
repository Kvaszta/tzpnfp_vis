import time
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct

from config import QDRANT_PATH, QDRANT_COLLECTION_NAME
from color_matcher import extract_color

def update_colors_in_db():
    print(f"[{time.strftime('%H:%M:%S')}] Csatlakozás a Qdrant adatbázishoz...", flush=True)
    client = QdrantClient(path=QDRANT_PATH)
    
    collection_info = client.get_collection(QDRANT_COLLECTION_NAME)
    total_points = collection_info.points_count
    print(f"[{time.strftime('%H:%M:%S')}] Összes termék száma: {total_points}", flush=True)
    
    offset = None
    processed_count = 0
    updated_count = 0
    batch_size = 1000
    
    print(f"[{time.strftime('%H:%M:%S')}] Színek ellenőrzése és frissítése...", flush=True)
    
    while True:
        points, offset = client.scroll(
            collection_name=QDRANT_COLLECTION_NAME,
            limit=batch_size,
            offset=offset,
            with_payload=True,
            with_vectors=False
        )
        
        for point in points:
            processed_count += 1
            payload = point.payload or {}
            
            # Név kinyerése
            product_name = payload.get("name", "")
            if not product_name:
                continue
                
            # Régi szín
            old_color = payload.get("color")
            
            # Új szín a color_matcher-rel
            new_color = extract_color(product_name)
            
            # Csak akkor frissítünk, ha eltérés van
            if old_color != new_color:
                # Payload frissítése a Qdrantban
                client.set_payload(
                    collection_name=QDRANT_COLLECTION_NAME,
                    payload={"color": new_color},
                    points=[point.id]
                )
                updated_count += 1
                
        # Folyamatjelző
        if processed_count % 5000 == 0:
            print(f"  Feldolgozva: {processed_count}/{total_points} (Frissítve eddig: {updated_count})", flush=True)
            
        if offset is None:
            break
            
    print(f"\n[{time.strftime('%H:%M:%S')}] KESZ! Osszesen {updated_count} termek szine lett pontositva.", flush=True)

if __name__ == "__main__":
    update_colors_in_db()
