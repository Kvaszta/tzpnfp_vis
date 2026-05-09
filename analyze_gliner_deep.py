import pandas as pd
import sys

sys.stdout.reconfigure(encoding='utf-8')

file_path = "results_gliner_batch_20260508_101618.xlsx"
df = pd.read_excel(file_path)

print("--- Nyers GLiNER Units (Top 20 leggyakoribb) ---")
print(df['GLiNER_Unit_Raw'].value_counts().head(20))

print("\n--- Minta az eredményekből (Match) ---")
matches = df[df['Top1_Status'] == 'MATCH']
for _, row in matches.head(5).iterrows():
    print(f"Input: {row['Input_Terméknév']}")
    print(f"  GLiNER: Brand='{row['GLiNER_Brand']}', Product='{row['GLiNER_Product']}', Model='{row['GLiNER_Model']}', Unit='{row['GLiNER_Unit_Raw']}'")
    print(f"  Találat: {row['Top1_Name']} (Score: {row['Top1_Score']})\n")

print("\n--- Minta az eredményekből (Variáció - Eltérő márka) ---")
brand_vars = df[df['Top1_Reason'].str.contains("Márka", na=False)]
for _, row in brand_vars.head(5).iterrows():
    print(f"Input: {row['Input_Terméknév']}")
    print(f"  GLiNER: Brand='{row['GLiNER_Brand']}', Product='{row['GLiNER_Product']}', Model='{row['GLiNER_Model']}'")
    print(f"  Találat: {row['Top1_Name']} | Reason: {row['Top1_Reason']}\n")

