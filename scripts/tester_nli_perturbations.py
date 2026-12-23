"""Le NLI sait-il distinguer une phrase vraie d'une phrase fausse ? (sans Groq)

Pour chaque item : une prémisse (extrait exact du Code), une phrase VRAIE et des phrases
FAUSSES obtenues en changeant un nombre, en inversant le sens, en niant ou en élargissant
la portée. On mesure si le score d'implication est plus haut pour les vraies phrases.

Usage : python scripts/tester_nli_perturbations.py
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.verification.nli import VerificateurNLI, nettoyer_premisse  # noqa: E402

FICHIER = "data/evaluation/nli_perturbations.jsonl"


def auc(positifs, negatifs):
    """Probabilité qu'une phrase vraie ait un meilleur score qu'une fausse (0,5 = hasard, 1 = parfait)."""
    paires = [(1.0 if p > n else 0.5 if p == n else 0.0) for p in positifs for n in negatifs]
    return sum(paires) / len(paires)


def main():
    items = [json.loads(l) for l in open(FICHIER, encoding="utf-8") if l.strip()]
    prem, hyp, meta = [], [], []
    for it in items:
        p = nettoyer_premisse(it["premisse"])
        prem.append(p); hyp.append(it["vrai"]); meta.append((it["id"], "vrai", it["vrai"]))
        for f in it["faux"]:
            prem.append(p); hyp.append(f["texte"]); meta.append((it["id"], f["type"], f["texte"]))

    scores = VerificateurNLI().scorer_paires(prem, hyp)
    vrais = [s["entailment"] for s, m in zip(scores, meta) if m[1] == "vrai"]
    faux = [s["entailment"] for s, m in zip(scores, meta) if m[1] != "vrai"]

    print(f"{len(vrais)} phrases vraies, {len(faux)} phrases fausses\n")
    for s, (i, t, texte) in zip(scores, meta):
        print(f"{i} {t:9s} entail={s['entailment']:.2f} contra={s['contradiction']:.2f} | {texte[:95]}")

    print(f"\nScore moyen : vraies {sum(vrais)/len(vrais):.2f} | fausses {sum(faux)/len(faux):.2f}")
    print(f"AUC global : {auc(vrais, faux):.2f}  (0,50 = hasard, 1,00 = séparation parfaite)")

    par_type = defaultdict(list)
    for s, (i, t, _) in zip(scores, meta):
        if t != "vrai":
            par_type[t].append(s["entailment"])
    print("\nPar type de faute (AUC vraies contre fausses de ce type ; part des fausses sous le seuil) :")
    for t, v in sorted(par_type.items()):
        print(f"  {t:9s} n={len(v):2d}  AUC={auc(vrais, v):.2f}  rejetées à 0,5 : {sum(x < 0.5 for x in v)}/{len(v)}")

    print("\nAu seuil 0,5 : vraies acceptées "
          f"{sum(x >= 0.5 for x in vrais)}/{len(vrais)} | fausses rejetées {sum(x < 0.5 for x in faux)}/{len(faux)}")
    meilleur = max(((t / 100), sum(x >= t / 100 for x in vrais) + sum(x < t / 100 for x in faux)) for t in range(5, 100, 5))
    print(f"Meilleur seuil sur cet échantillon : {meilleur[0]:.2f} ({meilleur[1]}/{len(vrais) + len(faux)} bien classées) "
          "- ne pas en déduire un seuil définitif, l'échantillon est petit.")


if __name__ == "__main__":
    main()