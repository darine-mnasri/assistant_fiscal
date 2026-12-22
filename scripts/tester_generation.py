"""Teste la génération sur quelques questions.

Usage (depuis la racine du projet) :
    python scripts/tester_generation.py "Quel est le taux de l'impôt sur les sociétés ?"
    python scripts/tester_generation.py --dev dev07 h09 h13
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

FICHIERS = ["data/evaluation/dev_questions.jsonl", "data/evaluation/dev_questions_2.jsonl"]


def charger_dev():
    out = {}
    for f in FICHIERS:
        if Path(f).exists():
            for ligne in Path(f).read_text(encoding="utf-8").splitlines():
                if ligne.strip():
                    q = json.loads(ligne)
                    out[q["id"]] = q
    return out


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)

    if args[0] == "--dev":
        dev = charger_dev()
        questions = [(i, dev[i]["question"], dev[i].get("reponse_attendue")) for i in args[1:]]
    else:
        questions = [("libre", " ".join(args), None)]

    from src.generation.generateur import creer_generateur

    gen = creer_generateur()
    for id_, question, attendu in questions:
        res = gen.repondre(question)
        print("=" * 80)
        print(f"[{id_}] {question}")
        print(f"information_trouvee : {res['information_trouvee']}  |  reponse_complete : {res['reponse_complete']}")
        print(f"REPONSE : {res['reponse']}")
        if attendu:
            print(f"ATTENDU : {attendu}")
        for s in res["sources"]:
            print(f"  source : article {s['article']}, pages {s['pages']} ({s['passage_id']})")
        print("  passages fournis : " + ", ".join(i.split("2026/")[-1] for i in res["passages_fournis"]))
        print(f"  ({len(res['passages_fournis'])} passages fournis au modèle"
              + (", ARTICLE TRONQUE" if res["contexte_tronque"] else "") + ")")


if __name__ == "__main__":
    main()