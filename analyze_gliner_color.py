import pandas as pd
import sys
import json

sys.stdout.reconfigure(encoding='utf-8')

file_path = "results_gliner_batch_20260508_103603.xlsx"
df = pd.read_excel(file_path)

colors_found = []

for idx, row in df.iterrows():
    try:
        ext_json = json.loads(row['Extracted_JSON'])
        color = ext_json.get('color')
        if color:
            colors_found.append(color.lower())
    except:
        pass
        
color_series = pd.Series(colors_found)
print("Unique colors extracted:")
print(color_series.value_counts())
