"""Vérifie les passages attendus de test_lot1.jsonl contre le corpus."""
import json

passages = {}
with open('data/processed/code_irpp_is_2026.jsonl', encoding='utf-8') as f:
    for line in f:
        p = json.loads(line)
        passages[p['id']] = p

# Index par article aussi
par_article = {}
for pid, p in passages.items():
    art = p['article']
    if art not in par_article:
        par_article[art] = []
    par_article[art].append(p)

with open('data/evaluation/test_lot1.jsonl', encoding='utf-8') as f:
    questions = [json.loads(l) for l in f if l.strip()]

for q in questions:
    print(f"\n{'='*60}")
    print(f"{q['id']} [{q['categorie']}] {q['question']}")
    print(f"Reponse attendue : {q['reponse_attendue']}")
    print(f"Articles attendus : {q['articles_attendus']}")

    # Chercher les passages attendus
    for pid_court in q.get('passages_attendus', []):
        # Format dans le fichier : "art51ter/1" -> chercher "code_irpp_is/2026/art51ter/1"
        pid_long = f"code_irpp_is/2026/{pid_court}"
        p = passages.get(pid_long)
        if p:
            print(f"  [{pid_long}] page={p['page_debut']} statut={p['statut']}")
            print(f"  {p['texte'][:300]}")
        else:
            # Essayer de trouver l'article dans le corpus
            art = q['articles_attendus'][0] if q['articles_attendus'] else None
            if art and art in par_article:
                print(f"  [passage {pid_court} INTROUVABLE mais article '{art}' existe]")
                for pp in par_article[art]:
                    print(f"    [{pp['id']}] page={pp['page_debut']} statut={pp['statut']}")
                    print(f"    {pp['texte'][:200]}")
            else:
                print(f"  [passage {pid_court} INTROUVABLE et article '{art}' absent du corpus]")
