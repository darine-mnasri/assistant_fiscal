"""Vérifie les textes complets des articles à problème."""
import json

passages = {}
with open('data/processed/code_irpp_is_2026.jsonl', encoding='utf-8') as f:
    for line in f:
        p = json.loads(line)
        art = p['article']
        if art not in passages:
            passages[art] = []
        passages[art].append(p)

# Articles à inspecter en détail
to_check = {
    '2': 'dev02 - 183 jours ?',
    '40': 'dev05 - 100 dinars par enfant ?',
    '52': 'dev08 - taux 10% honoraires (passage 1)',
    '44 ter': 'dev09 - 400 dinars zone communale',
    '44 sexies': 'dev10 - conditions retrait forfaitaire',
    '60': 'dev11 - 25 février revenus fonciers',
}

for art, label in to_check.items():
    print(f"\n{'='*60}")
    print(f"Article {art} ({label})")
    print('='*60)
    for p in passages.get(art, []):
        print(f"\n[{p['id']}]")
        print(p['texte'])
