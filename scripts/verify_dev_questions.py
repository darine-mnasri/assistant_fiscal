"""Vérifie les articles des dev_questions contre le corpus JSONL."""
import json

passages = {}
with open('data/processed/code_irpp_is_2026.jsonl', encoding='utf-8') as f:
    for line in f:
        p = json.loads(line)
        art = p['article']
        if art not in passages:
            passages[art] = []
        passages[art].append(p)

articles_a_verifier = ['1','2','5','6','40','41','49','52','44 ter','44 sexies','60','62','27','59 ter','61']

for art in articles_a_verifier:
    if art in passages:
        print(f"\nArticle {art}: {len(passages[art])} passage(s)")
        for p in passages[art]:
            print(f"  [{p['id']}] page={p['page_debut']} statut={p['statut']}")
            print(f"  {p['texte'][:200]}")
    else:
        print(f"\nArticle {art}: *** INTROUVABLE dans le JSONL ***")
