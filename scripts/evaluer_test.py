"""Evaluation finale sur le jeu de test fige : data/evaluation/test_lot1.jsonl + test_lot2.jsonl.

Pour chaque question le generateur repond ; le script enregistre la reponse, les sources et
les passages recuperes, puis calcule :
  - abstention : parmi les questions sans reponse, combien d'abstentions (par categorie) ;
  - couverture : parmi les questions avec reponse, combien de reponses donnees (par categorie) ;
  - recherche  : Recall@1/3/5 sur l'article attendu et sur le passage attendu.
La JUSTESSE du contenu des reponses n'est pas calculee ici : elle se verifie dans le PDF
(on envoie resultats_test.jsonl pour la relecture).

Usage (depuis la racine du projet) :
    python scripts/evaluer_test.py                  # les 60 questions (reprend ou on s'est arrete)
    python scripts/evaluer_test.py --limite 3       # essai rapide
    python scripts/evaluer_test.py --resume         # affiche seulement le bilan des resultats deja enregistres
    python scripts/evaluer_test.py --ids t05 t19 --sortie data/evaluation/resultats_test_apres_correction.jsonl
                                                    # refait seulement ces questions, dans un autre fichier
Quand le quota Groq du jour est atteint, le script s'arrete proprement : relancer plus tard
la meme commande (les questions deja traitees ne sont pas refaites).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

FICHIERS = ["data/evaluation/test_lot1.jsonl", "data/evaluation/test_lot2.jsonl"]
SORTIE = Path("data/evaluation/resultats_test.jsonl")
PREFIXE = "code_irpp_is/2026/"


def lire_questions():
    out = []
    for f in FICHIERS:
        p = Path(f)
        if not p.exists():
            sys.exit(f"Fichier introuvable : {f}")
        out += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    ids = [q["id"] for q in out]
    assert len(ids) == len(set(ids)), "identifiants de questions en double"
    return out


def lire_resultats():
    if not SORTIE.exists():
        return {}
    res = {}
    for l in SORTIE.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            res[r["id"]] = r
    return res


def interroger(gen, q):
    """Pose la question en memorisant l'ordre des passages renvoyes par la recherche."""
    trace = {"recuperes": []}
    retriever = gen.retriever
    original = retriever.invoke

    def espion(texte, *a, **k):
        docs = original(texte, *a, **k)
        trace["recuperes"] = [d.metadata.get("id", "") for d in docs]
        trace["articles"] = [str(d.metadata.get("article")) for d in docs]
        return docs

    try:
        object.__setattr__(retriever, "invoke", espion)
        res = gen.repondre(q["question"])
    finally:
        try:
            object.__delattr__(retriever, "invoke")
        except AttributeError:
            pass
    articles = []
    for a in trace.get("articles", []):
        if a not in articles:
            articles.append(a)
    return {
        "id": q["id"], "lot": q.get("lot"), "categorie": q["categorie"],
        "question": q["question"],
        "attendu": q["comportement_attendu"],
        "articles_attendus": q.get("articles_attendus", []),
        "passages_attendus": q.get("passages_attendus", []),
        "information_trouvee": res["information_trouvee"],
        "reponse_complete": res.get("reponse_complete"),
        "reponse": res["reponse"],
        "sources": [(s["article"], s["pages"], s["passage_id"]) for s in res["sources"]],
        "passages": [pid for s in res["sources"] for pid in s["passage_id"].split(", ") if pid],
        "recuperes": trace["recuperes"],
        "articles_recuperes": articles,
        "passages_fournis": res.get("passages_fournis", []),
        "contexte_tronque": res.get("contexte_tronque"),
    }


def rang(trouves, attendus):
    r = [trouves.index(a) + 1 for a in attendus if a in trouves]
    return min(r) if r else None


def rappel(rangs, k):
    return sum(1 for r in rangs if r is not None and r <= k) / len(rangs) if rangs else 0.0


def bilan(resultats, questions):
    ids = {q["id"] for q in questions}
    R = [r for i, r in resultats.items() if i in ids]
    sans = [r for r in R if r["attendu"] == "abstention"]
    avec = [r for r in R if r["attendu"] == "reponse"]
    print("=" * 80)
    print(f"Questions traitees : {len(R)}/{len(questions)}")

    if sans:
        bonnes = [r for r in sans if r["information_trouvee"] is False]
        print(f"\nABSTENTION (questions sans reponse) : {len(bonnes)}/{len(sans)} = {len(bonnes)/len(sans):.2f}")
        par = defaultdict(list)
        for r in sans:
            par[r["categorie"]].append(r["information_trouvee"] is False)
        for c, v in sorted(par.items()):
            print(f"   {c:<30} {sum(v)}/{len(v)}")
        for r in sans:
            if r["information_trouvee"] is not False:
                print(f"   REPONSE INDUE {r['id']} : {r['question']}\n        -> {r['reponse'][:220]}")

    if avec:
        donnees = [r for r in avec if r["information_trouvee"]]
        print(f"\nCOUVERTURE (questions avec reponse) : {len(donnees)}/{len(avec)} = {len(donnees)/len(avec):.2f}")
        par = defaultdict(list)
        for r in avec:
            par[r["categorie"]].append(bool(r["information_trouvee"]))
        for c, v in sorted(par.items()):
            print(f"   {c:<30} {sum(v)}/{len(v)}")
        for r in avec:
            if not r["information_trouvee"]:
                print(f"   REFUS A TORT {r['id']} : {r['question']}")
        part = [r for r in donnees if r.get("reponse_complete") is False]
        print(f"   reponses partielles : {len(part)}")

        # recherche : ordre des passages renvoyes par le reranker ; article cite = recherche directe
        r_art, r_pas = [], []
        for r in avec:
            if r["recuperes"]:
                ra = rang(r["articles_recuperes"], [str(a) for a in r["articles_attendus"]])
            else:  # question qui cite l'article : recherche directe dans l'article
                dans = {pid.split("/art")[-1].split("/")[0] for pid in r["passages_fournis"]}
                att = {str(a).replace(" ", "") for a in r["articles_attendus"]}
                ra = 1 if dans & att else None
            r_art.append(ra)
            if r["recuperes"] and r["passages_attendus"]:
                r_pas.append(rang(r["recuperes"], [PREFIXE + p for p in r["passages_attendus"]]))
        print("\nRECHERCHE (questions avec reponse)")
        print(f"   article attendu  R@1 {rappel(r_art,1):.2f}  R@3 {rappel(r_art,3):.2f}  R@5 {rappel(r_art,5):.2f}   ({len(r_art)} questions)")
        if r_pas:
            print(f"   passage attendu  R@1 {rappel(r_pas,1):.2f}  R@3 {rappel(r_pas,3):.2f}  R@5 {rappel(r_pas,5):.2f}   ({len(r_pas)} questions, hors articles cites)")
        for r, ra in zip(avec, r_art):
            if ra is None:
                print(f"   ARTICLE RATE {r['id']} : attendu {r['articles_attendus']} ; recuperes {r['articles_recuperes'][:5]}")
    print("=" * 80)


def main():
    global SORTIE
    args = sys.argv[1:]
    if "--sortie" in args:
        SORTIE = Path(args[args.index("--sortie") + 1])
    questions = lire_questions()
    if "--ids" in args:
        debut = args.index("--ids") + 1
        ids = []
        for a in args[debut:]:
            if a.startswith("--"):
                break
            ids.append(a)
        inconnus = [i for i in ids if i not in {q["id"] for q in questions}]
        if inconnus:
            sys.exit(f"Identifiants inconnus : {inconnus}")
        questions = [q for q in questions if q["id"] in ids]
    if "--resume" in args:
        bilan(lire_resultats(), questions)
        return
    if "--limite" in args:
        questions = questions[: int(args[args.index("--limite") + 1])]

    from src.generation.generateur import creer_generateur

    gen = creer_generateur()
    resultats = lire_resultats()
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    for q in questions:
        if q["id"] in resultats:
            continue
        try:
            enreg = interroger(gen, q)
        except RuntimeError as e:
            print(f"\nARRET : {e}\nRelance la meme commande plus tard : les questions deja faites sont conservees.")
            break
        with SORTIE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(enreg, ensure_ascii=False) + "\n")
        resultats[q["id"]] = enreg
        etat = "REPOND" if enreg["information_trouvee"] else "S'ABSTIENT"
        print(f"{q['id']:<5} attendu={q['comportement_attendu']:<10} {etat:<11} {enreg['reponse'][:80]!r}")
    bilan(resultats, questions)


if __name__ == "__main__":
    main()