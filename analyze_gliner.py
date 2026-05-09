import pandas as pd
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

file_path = "results_gliner_batch_20260508_101618.xlsx"
df = pd.read_excel(file_path)

print("--- Általános Statisztika ---")
print(df['Top1_Status'].value_counts())

print("\n--- Érvényes Egységek (GLiNER_Unit_Valid) ---")
print(df['GLiNER_Unit_Valid'].value_counts())

print("\n--- VARIÁCIÓ okok ---")
variations = df[df['Top1_Status'] == 'VARIÁCIÓ']
if not variations.empty:
    print(variations['Top1_Reason'].value_counts().head(10))

print("\n--- Hiányzó kinyerések (Brand, Product, Model is üres) ---")
missing_all = df[(df['GLiNER_Brand'].isna() | (df['GLiNER_Brand'] == '')) & 
                 (df['GLiNER_Product'].isna() | (df['GLiNER_Product'] == '')) & 
                 (df['GLiNER_Model'].isna() | (df['GLiNER_Model'] == ''))]
print(f"Ilyen sorok száma: {len(missing_all)}")

print("\n--- Eltérő Egység miatti VARIÁCIÓK ---")
unit_diffs = variations[variations['Top1_Reason'].str.contains("Eltérő mértékegység", na=False)]
print(f"Eltérő mértékegység miatti variációk száma: {len(unit_diffs)}")
if not unit_diffs.empty:
    for _, row in unit_diffs.head(5).iterrows():
        print(f"Kért: {row['Input_Terméknév']} | Extracted Unit: {row['GLiNER_Unit_Raw']} | Valid: {row['GLiNER_Unit_Valid']} | Reason: {row['Top1_Reason']}")

print("\n--- Eltérő terméktípus miatti VARIÁCIÓK (Semantic Trap Guard) ---")
type_diffs = variations[variations['Top1_Reason'].str.contains("Eltérő terméktípus", na=False)]
print(f"Eltérő terméktípus miatti variációk száma: {len(type_diffs)}")
if not type_diffs.empty:
    for _, row in type_diffs.head(5).iterrows():
        print(f"Kért: {row['Input_Terméknév']} | Kapott (Top1): {row['Top1_Name']} | Reason: {row['Top1_Reason']}")

