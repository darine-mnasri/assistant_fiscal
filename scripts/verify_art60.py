import json
with open('data/processed/code_irpp_is_2026.jsonl', encoding='utf-8') as f:
    for line in f:
        p = json.loads(line)
        if p['article'] == '60':
            print(f"[{p['id']}] page={p['page_debut']}")
            print(p['texte'])
            print()
