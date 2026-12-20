"""Vérifie les passages attendus de dev_questions_2.jsonl contre le corpus."""
import json

passages = {}
with open('data/processed/code_irpp_is_2026.jsonl', encoding='utf-8') as f:
    for line in f:
        p = json.loads(line)
        passages[p['id']] = p

with open('data/evaluation/dev_questions_2.jsonl', encoding='utf-8') as f:
    questions = [json.loads(l) for l in f if l.strip()]

for q in questions:
    print(f"\n{'='*60}")
    print(f"{q['id']} | {q['question']}")
    print(f"Reponse attendue : {q['reponse_attendue']}")
    for pid in q.get('passages_attendus', []):
        p = passages.get(pid)
        if p:
            print(f"[{pid}] page={p['page_debut']} statut={p['statut']}")
            print(p['texte'])
        else:
            print(f"[{pid}] INTROUVABLE")
