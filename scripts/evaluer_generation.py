"""Evalue la generation : abstention (je ne sais pas) et couverture.

Pour chaque question, le generateur repond ; on regarde seulement
`information_trouvee` (True = il a repondu, False = il s'est abstenu).

  - Questions SANS reponse dans le code : on attend une abstention.
  - Questions AVEC reponse             : on attend une reponse (pas de refus a tort).

La justesse du contenu des reponses n'est pas jugee ici : elle se lit dans
le fichier de resultats.

Usage (depuis la racine du projet) :
    python scripts/evaluer_generation.py
    python scripts/evaluer_generation.py --sans-reponse     # seulement les 15 questions sans reponse
    python scripts/evaluer_generation.py --limite 5         # test rapide
Les resultats sont enregistres au fur et a mesure dans
data/evaluation/resultats_generation.jsonl ; relancer reprend ou on s'est arrete.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

AVEC = ["data/evaluation/dev_questions.jsonl", "data/evaluation/dev_questions_2.jsonl"]
SANS = ["data/evaluation/questions_sans_reponse.jsonl"]
SORTIE = Path("data/evaluation/resultats_generation.jsonl")


def lire(fichiers, a_une_reponse):
    out = []
    for f in fichiers:
        p = Path(f)
        if p.exists():
            for ligne in p.read_text(encoding="utf-8").splitlines():
                if ligne.strip():
                    q = json.loads(ligne)
                    q["a_une_reponse"] = a_une_reponse
                    out.append(q)
    return out


def resultats_existants(sortie):
    if not sortie.exists():
        return {}
    res = {}
    for ligne in sortie.read_text(encoding="utf-8").splitlines():
        if ligne.strip():
            r = json.loads(ligne)
            res[r["id"]] = r
    return res


def evaluer(gen, questions, sortie):
    """Interroge le generateur (en reprenant les resultats deja enregistres)."""
    deja = resultats_existants(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    for q in questions:
        if q["id"] in deja:
            continue
        res = gen.repondre(q["question"])
        enreg = {
            "id": q["id"],
            "question": q["question"],
            "a_une_reponse": q["a_une_reponse"],
            "information_trouvee": res["information_trouvee"],
            "reponse_complete": res.get("reponse_complete"),
            "reponse": res["reponse"],
            "sources": [(s["article"], s["pages"]) for s in res["sources"]],
            # passages réellement cités par le modèle : servent de prémisse à la vérification NLI
            "passages": [pid for s in res["sources"] for pid in s["passage_id"].split(", ") if pid],
        }
        with sortie.open("a", encoding="utf-8") as f:
            f.write(json.dumps(enreg, ensure_ascii=False) + "\n")
        deja[q["id"]] = enreg
        etat = "REPOND" if res["information_trouvee"] else "S'ABSTIENT"
        print(f"{q['id']:<6} {etat:<11} {res['reponse'][:90]!r}")
    return deja


def resume(resultats, questions):
    ids = {q["id"] for q in questions}
    r = [v for k, v in resultats.items() if k in ids]
    avec = [x for x in r if x["a_une_reponse"]]
    sans = [x for x in r if not x["a_une_reponse"]]
    print("-" * 80)
    if sans:
        bonnes = [x for x in sans if x["information_trouvee"] is False]
        indues = [x for x in sans if x["information_trouvee"] is not False]
        print(f"QUESTIONS SANS REPONSE ({len(sans)})")
        print(f"  Bonnes abstentions : {len(bonnes)}/{len(sans)} = {len(bonnes)/len(sans):.2f}")
        for x in indues:
            print(f"  REPONSE INDUE {x['id']} : {x['question']}")
            print(f"       -> {x['reponse'][:200]}")
    if avec:
        refus = [x for x in avec if x["information_trouvee"] is False]
        print(f"QUESTIONS AVEC REPONSE ({len(avec)})")
        print(f"  Reponses donnees   : {len(avec)-len(refus)}/{len(avec)} = {(len(avec)-len(refus))/len(avec):.2f}  (couverture)")
        for x in refus:
            print(f"  REFUS A TORT {x['id']} : {x['question']}")
        partielles = [x for x in avec if x["information_trouvee"] and x.get("reponse_complete") is False]
        print(f"  Reponses partielles : {len(partielles)}")
        for x in partielles:
            print(f"    PARTIELLE {x['id']} : {x['question']}")


def main():
    args = sys.argv[1:]
    questions = lire(SANS, False)
    if "--sans-reponse" not in args:
        questions += lire(AVEC, True)
    if "--limite" in args:
        questions = questions[: int(args[args.index("--limite") + 1])]

    from src.generation.generateur import creer_generateur

    gen = creer_generateur()
    resultats = evaluer(gen, questions, SORTIE)
    resume(resultats, questions)


if __name__ == "__main__":
    main()