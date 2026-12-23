"""Vérifie par NLI (version 2) les réponses déjà produites. Aucun appel Groq.

Chaque réponse est découpée en faits simples ; chaque fait reçoit un statut :
  soutenu      : un passage du texte l'implique
  contredit    : aucun passage ne l'implique et l'un d'eux le contredit      -> alerte forte
  non confirmé : aucun passage ne l'implique ni ne le contredit              -> alerte faible
Un nombre cité qui ne figure pas dans les passages est signalé en plus.

Usage :
  python scripts/verifier_nli.py                          # toutes les réponses
  python scripts/verifier_nli.py --ids h11 h14 dev07      # quelques questions
  python scripts/verifier_nli.py --seuil-entail 0.6 --seuil-contra 0.4
  python scripts/verifier_nli.py data/evaluation/resultats_generation.jsonl
"""
import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.verification.nli import VerificateurNLI  # noqa: E402

FICHIER_PAR_DEFAUT = "data/evaluation/resultats_generation_v2.jsonl"
CORPUS = "data/processed/code_irpp_is_2026.jsonl"
SORTIE = "data/evaluation/verification_nli.jsonl"


def retirer_amorce(texte: str, passage: int) -> str:
    """Les passages 2, 3... commencent par un rappel du début du paragraphe, terminé par '[...]'.
    On le retire : le texte de l'article redevient continu."""
    if passage and passage > 1:
        i = texte.find("[...]")
        if 0 <= i < 260:
            return texte[i + len("[...]"):].strip()
    return texte


def charger_corpus(chemin: str):
    """Pour chaque article : un seul texte continu (passages remis bout à bout, notes comprises)."""
    par_article = defaultdict(list)
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            if not ligne.strip():
                continue
            d = json.loads(ligne)
            passage = d.get("passage") or 1
            texte = retirer_amorce(d["texte"], passage)
            notes = " ".join(str(n) for n in (d.get("notes_bas_de_page") or []))
            par_article[str(d.get("article"))].append((passage, (texte + " " + notes).strip()))
    return {a: " ".join(t for _, t in sorted(v)) for a, v in par_article.items()}


def articles_cites(sources):
    """Accepte les deux formats : [article, pages] ou {"article": ..., "pages": ...}."""
    vus = []
    for s in sources or []:
        a = str(s.get("article") if isinstance(s, dict) else s[0])
        if a not in vus:
            vus.append(a)
    return vus


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fichier", nargs="?", default=FICHIER_PAR_DEFAUT)
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--seuil-entail", type=float, default=0.5)
    ap.add_argument("--seuil-contra", type=float, default=0.5)
    args = ap.parse_args()

    corpus = charger_corpus(CORPUS)
    lignes = [json.loads(l) for l in open(args.fichier, encoding="utf-8") if l.strip()]
    lignes = [r for r in lignes if r.get("information_trouvee") and r.get("sources")]
    if args.ids:
        lignes = [r for r in lignes if r["id"] in set(args.ids)]
    print(f"{len(lignes)} réponses à vérifier (abstentions ignorées) | "
          f"soutenu si entail >= {args.seuil_entail} ; contredit si contra > {args.seuil_contra}")

    verif = VerificateurNLI()
    sorties, t0 = [], time.time()
    compte = defaultdict(int)
    for r in lignes:
        arts = articles_cites(r["sources"])
        texte_articles = [corpus[a] for a in arts if a in corpus]
        if not texte_articles:
            print(f"{r['id']}: articles {arts} introuvables dans le corpus")
            continue
        faits = verif.verifier(r["reponse"], texte_articles, args.seuil_entail, args.seuil_contra)
        statuts = [x["statut"] for x in faits]
        if "contredit" in statuts:
            niveau = "CONTREDIT"
        elif "non confirmé" in statuts or any(x["nombres_absents"] for x in faits):
            niveau = "A VERIFIER"
        else:
            niveau = "OK"
        compte[niveau] += 1
        print(f"\n[{r['id']}] {niveau}  ({len(faits)} faits, articles {', '.join(arts)})")
        for x in faits:
            etiquette = {"soutenu": "   ", "non confirmé": " ? ", "contredit": "!!!"}[x["statut"]]
            extra = f"  chiffres absents: {x['nombres_absents']}" if x["nombres_absents"] else ""
            print(f" {etiquette} entail={x['p_entail']:.2f} contra={x['p_contra']:.2f}{extra} | {x['phrase'][:105]}")
        sorties.append({"id": r["id"], "niveau": niveau, "faits": faits})

    Path(SORTIE).parent.mkdir(parents=True, exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8") as f:
        for s in sorties:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    print(f"\nRésumé sur {len(sorties)} réponses : OK {compte['OK']} | A VERIFIER {compte['A VERIFIER']} "
          f"| CONTREDIT {compte['CONTREDIT']}")
    for niv in ("CONTREDIT", "A VERIFIER"):
        ids = [s["id"] for s in sorties if s["niveau"] == niv]
        if ids:
            print(f"  {niv} : {', '.join(ids)}")
    print(f"Durée : {time.time() - t0:.0f} s. Détail dans {SORTIE}")


if __name__ == "__main__":
    main()