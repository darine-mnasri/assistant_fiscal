"""Evalue la recherche (retrieval) : Recall@k et MRR.

Deux niveaux de mesure :
  - ARTICLE : un des articles attendus est dans les k premiers passages
              (tous les articles attendus si "tous_requis": true).
  - PASSAGE : (si "passages_attendus" existe) un des passages attendus
              est dans les k premiers.

Usage (depuis la racine du projet) :
    python scripts/evaluer_retrieval.py                   # hybride + reranker
    python scripts/evaluer_retrieval.py --sans-reranker   # hybride seul
    python scripts/evaluer_retrieval.py --vecteur --sans-reranker   # vecteurs seuls
    python scripts/evaluer_retrieval.py --limite 5        # test rapide, 5 questions
    python scripts/evaluer_retrieval.py data/evaluation/dev_questions_2.jsonl
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

DEFAUT = ["data/evaluation/dev_questions.jsonl", "data/evaluation/dev_questions_2.jsonl"]
KS = (1, 3, 5, 10)


def _norm(x):
    return str(x).strip().lower()


def rang_articles(articles_trouves, attendus, tous_requis=False):
    """Rang du premier succes (ou du dernier article requis si tous_requis)."""
    attendus = [_norm(a) for a in attendus]
    trouves = [_norm(a) for a in articles_trouves]
    rangs = []
    for a in attendus:
        rangs.append(trouves.index(a) + 1 if a in trouves else None)
    if tous_requis:
        return None if None in rangs else max(rangs)
    valides = [r for r in rangs if r is not None]
    return min(valides) if valides else None


def rang_passages(ids_trouves, ids_attendus):
    rangs = [ids_trouves.index(i) + 1 for i in ids_attendus if i in ids_trouves]
    return min(rangs) if rangs else None


def calculer_metriques(rangs):
    n = len(rangs)
    if n == 0:
        return {k: 0.0 for k in KS}, 0.0
    recall = {k: sum(1 for r in rangs if r is not None and r <= k) / n for k in KS}
    mrr = sum(1 / r for r in rangs if r is not None) / n
    return recall, mrr


def afficher(titre, rangs):
    recall, mrr = calculer_metriques(rangs)
    print(f"{titre} ({len(rangs)} questions)")
    for k in KS:
        print(f"  Recall@{k:<2} = {recall[k]:.2f}")
    print(f"  MRR       = {mrr:.3f}")


def main():
    args = sys.argv[1:]
    hybride = "--vecteur" not in args
    reranker = "--sans-reranker" not in args
    limite = None
    if "--limite" in args:
        limite = int(args[args.index("--limite") + 1])
        args.remove(str(limite))
    fichiers = [a for a in args if not a.startswith("--")] or DEFAUT
    questions = []
    for fich in fichiers:
        p = Path(fich)
        if not p.exists():
            print(f"(fichier absent, ignore : {fich})")
            continue
        with p.open(encoding="utf-8") as f:
            questions += [json.loads(l) for l in f if l.strip()]

    from src.retrieval.langchain_retriever import create_retriever

    if limite:
        questions = questions[:limite]
    print(f"Mode : {'hybride' if hybride else 'vecteurs seuls'}, "
          f"reranker : {'oui' if reranker else 'non'}, {len(questions)} questions")

    retriever = create_retriever(
        top_k=max(KS), hybride=hybride, utiliser_reranker=reranker
    )
    debut = time.time()

    r_art, r_pas = [], []
    print(f"{'id':<6} {'art':<5} {'pass':<5} {'attendu':<12} articles renvoyes (top 5)")
    print("-" * 84)
    for q in questions:
        docs = retriever.invoke(q["question"])
        arts = [d.metadata["article"] for d in docs]
        ids = [d.metadata["id"] for d in docs]
        ra = rang_articles(arts, q["articles_attendus"], q.get("tous_requis", False))
        r_art.append(ra)
        if q.get("passages_attendus"):
            rp = rang_passages(ids, q["passages_attendus"])
            r_pas.append(rp)
        else:
            rp = "-"
        att = ",".join(str(a) for a in q["articles_attendus"])
        print(f"{q['id']:<6} {str(ra or 'RATE'):<5} {str(rp or 'RATE'):<5} {att:<12} {arts[:5]}")

    print("-" * 84)
    print(f"Temps : {time.time() - debut:.0f} s")
    afficher("NIVEAU ARTICLE", r_art)
    if r_pas:
        afficher("NIVEAU PASSAGE", r_pas)


if __name__ == "__main__":
    main()
    