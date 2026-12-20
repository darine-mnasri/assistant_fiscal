"""Marque des questions de dev comme verifiees (verifie=true).

Usage :
    python scripts/marquer_verifie.py dev01 dev02 ...
    python scripts/marquer_verifie.py --liste
"""
import json
import sys
from pathlib import Path

FICHIER = Path("data/evaluation/dev_questions.jsonl")


def lire():
    # Une question JSON par ligne ; on ignore les lignes vides.
    with FICHIER.open(encoding="utf-8") as f:
        return [json.loads(ligne) for ligne in f if ligne.strip()]


def ecrire(questions):
    with FICHIER.open("w", encoding="utf-8") as f:
        for q in questions:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)

    questions = lire()

    if args == ["--liste"]:
        for q in questions:
            etat = "OK " if q.get("verifie") else "-- "
            print(f"{etat}{q['id']}  {q['question']}")
        return

    connus = {q["id"] for q in questions}
    inconnus = [a for a in args if a not in connus]
    if inconnus:
        print(f"Ids inconnus : {inconnus}")
        sys.exit(1)

    for q in questions:
        if q["id"] in args:
            q["verifie"] = True
    ecrire(questions)
    print(f"{len(args)} question(s) marquee(s) verifiee(s).")


if __name__ == "__main__":
    main()