"""Marque des questions de dev comme verifiees (verifie=true).

Usage :
    python scripts/marquer_verifie.py dev01 dev02 ...
    python scripts/marquer_verifie.py --fichier data/evaluation/test_lot1.jsonl t01 t02 ...
    python scripts/marquer_verifie.py --liste
    python scripts/marquer_verifie.py --fichier data/evaluation/test_lot1.jsonl --liste
"""
import json
import sys
from pathlib import Path

FICHIER_DEFAUT = Path("data/evaluation/dev_questions.jsonl")


def lire(fichier):
    with fichier.open(encoding="utf-8") as f:
        return [json.loads(ligne) for ligne in f if ligne.strip()]


def ecrire(fichier, questions):
    with fichier.open("w", encoding="utf-8") as f:
        for q in questions:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)

    # Extraire --fichier
    fichier = FICHIER_DEFAUT
    if "--fichier" in args:
        idx = args.index("--fichier")
        if idx + 1 >= len(args):
            print("--fichier attend un chemin en argument")
            sys.exit(1)
        fichier = Path(args[idx + 1])
        args = args[:idx] + args[idx + 2:]

    if not fichier.exists():
        print(f"Fichier introuvable : {fichier}")
        sys.exit(1)

    questions = lire(fichier)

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
    ecrire(fichier, questions)
    print(f"{len(args)} question(s) marquee(s) verifiee(s) dans {fichier}.")


if __name__ == "__main__":
    main()
