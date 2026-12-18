"""Compare les passages extraits (JSONL) avec le PDF d'origine.

Usage (depuis la racine du projet) :
  python scripts/verifier_article.py info
  python scripts/verifier_article.py article 44
  python scripts/verifier_article.py article "39 quinquies"
  python scripts/verifier_article.py page 12
  python scripts/verifier_article.py page 73-76

Options :
  --tout            ne pas tronquer les textes longs
  --sortie fichier  ecrire le resultat dans un fichier UTF-8 (accents corrects)
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf

JSONL = Path("data/processed/code_irpp_is_2026.jsonl")
PDF = Path("data/raw/code_irpp_is/2026/code_irpp_is_2026.pdf")
SUFFIXES = "bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies"
LIMITE = 1500

sys.stdout.reconfigure(errors="replace")


def norm(s):
    return re.sub(r"\s+", "", str(s).lower())


def couper(texte, tout):
    if tout or len(texte) <= LIMITE:
        return texte
    return texte[:LIMITE] + f"\n[... coupé, {len(texte)} caractères au total ; ajoutez --tout]"


def charger_passages():
    with open(JSONL, encoding="utf-8") as f:
        return [json.loads(ligne) for ligne in f if ligne.strip()]


def motif_entete(numero):
    if numero.strip() == "1":
        n = "(?:1|PREMIER)"
    else:
        n = re.escape(numero.strip()).replace(r"\ ", r"\s*")
    return re.compile(
        rf"^\s*(?:ARTICLE|Article)\s+{n}\b(?!\s*(?:{SUFFIXES}))",
        re.MULTILINE,
    )


def cmd_info():
    doc = pymupdf.open(PDF)
    vides = [i for i, p in enumerate(doc, start=1) if len(p.get_text("text").strip()) < 50]
    print(f"PDF : {doc.page_count} pages")
    print(f"Pages sans texte (scan ou vide) : {vides if vides else 'aucune'}")
    passages = charger_passages()
    articles = {p["article"] for p in passages}
    print(f"JSONL : {len(passages)} passages, {len(articles)} articles distincts")
    print("Statuts :", dict(Counter(p["statut"] for p in passages)))


def cmd_article(numero, tout):
    passages = [p for p in charger_passages() if norm(p["article"]) == norm(numero)]
    print(f"=== Article {numero} : {len(passages)} passage(s) extrait(s) ===")
    for p in passages:
        print(f"\n--- {p['id']} | pages {p['pages']} | statut {p['statut']} "
              f"| {len(p['texte'])} caractères")
        print(couper(p["texte"], tout))
        for n in p["notes_bas_de_page"]:
            print("   NOTE :", n)

    doc = pymupdf.open(PDF)
    motif = motif_entete(numero)
    trouvees = [i for i, page in enumerate(doc, start=1)
                if motif.search(page.get_text("text"))]
    print(f"\n=== PDF : en-tête de l'article {numero} trouvé en page(s) PDF {trouvees} ===")
    if trouvees:
        i = trouvees[0]
        print(f"--- texte brut de la page PDF {i} ---")
        print(couper(doc[i - 1].get_text("text"), tout))
    else:
        print("Introuvable dans le PDF : article abrogé, ou en-tête écrit autrement.")


def cmd_page(n, tout):
    """Affiche une page PDF (12) ou une serie de pages (73-76)."""
    doc = pymupdf.open(PDF)
    debut, _, fin = str(n).partition("-")
    for i in range(int(debut), int(fin or debut) + 1):
        print(f"--- page PDF {i} (page imprimee {i + 24}) ---")
        print(couper(doc[i - 1].get_text("text"), tout))


if __name__ == "__main__":
    argv = sys.argv[1:]
    tout = "--tout" in argv
    sortie = None
    if "--sortie" in argv:
        i = argv.index("--sortie")
        sortie = argv[i + 1]
        del argv[i:i + 2]
    args = [a for a in argv if a != "--tout"]
    if sortie:
        sys.stdout = open(sortie, "w", encoding="utf-8")
    if args[:1] == ["info"]:
        cmd_info()
    elif args[:1] == ["article"] and len(args) == 2:
        cmd_article(args[1], tout)
    elif args[:1] == ["page"] and len(args) == 2:
        cmd_page(args[1], tout)
    else:
        print(__doc__)