"""Controle automatique : chaque chiffre important du PDF est-il dans les passages ?

Pour chaque article, on lit le texte de l'article directement dans le PDF et on releve :
  - les pourcentages        (ex. 20%, 7,50%)
  - les montants en dinars  (ex. 5.000,001Dinars, 500dinars)
  - les dates               (ex. 23/12/2020)
On verifie ensuite que chacun figure dans les passages extraits (texte + notes de bas de page).
Un element MANQUANT est a verifier a la main : soit l'extraction a perdu quelque chose,
soit la valeur vient d'une note de bas de page d'un autre article (faux positif possible).

Usage (depuis la racine du projet) :
  python scripts/controle_auto.py
  python scripts/controle_auto.py --sortie controle_auto.txt
"""
import json
import re
import sys
from pathlib import Path

JSONL = Path("data/processed/code_irpp_is_2026.jsonl")
PDF = Path("data/raw/code_irpp_is/2026/code_irpp_is_2026.pdf")
SUFFIXES = "bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies"

RE_ENTETE = re.compile(
    rf"^\s*(?:ARTICLE|Article)\s+(PREMIER|\d+)(?:\s*({SUFFIXES}))?(?![\wé])",
    re.MULTILINE,
)
# applique sur du texte SANS espaces (les retours a la ligne coupent parfois un nombre)
RE_POURCENT = re.compile(r"\d+(?:[.,]\d+)?%")
RE_MONTANT = re.compile(r"\d[\d.,]*(?:dinars?|DT)", re.I)
RE_DATE = re.compile(r"\d{1,2}/\d{1,2}/\d{2,4}")

sys.stdout.reconfigure(errors="replace")


def sans_espaces(t):
    return re.sub(r"\s+", "", t.replace("\u00a0", " "))


def cle_article(num, suffixe):
    base = "1" if num.upper() == "PREMIER" else num
    return f"{base} {suffixe.lower()}" if suffixe else base


def texte_pdf(source):
    if str(source).lower().endswith(".pdf"):
        import pymupdf

        doc = pymupdf.open(source)
        return "\n".join(p.get_text("text") for p in doc)
    return Path(source).read_text(encoding="utf-8")


def articles_du_pdf(texte):
    reperes = list(RE_ENTETE.finditer(texte))
    out = {}
    for i, m in enumerate(reperes):
        fin = reperes[i + 1].start() if i + 1 < len(reperes) else len(texte)
        out.setdefault(cle_article(m.group(1), m.group(2)), texte[m.start():fin])
    return out


def jetons(texte):
    t = sans_espaces(texte)
    return set(RE_POURCENT.findall(t)) | set(m.lower() for m in RE_MONTANT.findall(t)) \
        | set(RE_DATE.findall(t))


def main(source):
    passages = [json.loads(l) for l in open(JSONL, encoding="utf-8") if l.strip()]
    par_article = {}
    for p in passages:
        par_article.setdefault(p["article"], []).append(
            p["texte"] + " " + " ".join(p["notes_bas_de_page"]))
    pdf = articles_du_pdf(texte_pdf(source))

    total, manquants_total, articles_a_voir = 0, 0, 0
    for art in sorted(par_article, key=lambda a: (int(re.match(r"\d+", a).group()), a)):
        if art not in pdf:
            print(f"Article {art} : introuvable dans le PDF (à vérifier)")
            continue
        disponibles = sans_espaces(" ".join(par_article[art])).lower()
        attendus = jetons(pdf[art])
        manquants = sorted(j for j in attendus if sans_espaces(j).lower() not in disponibles)
        total += len(attendus)
        manquants_total += len(manquants)
        if manquants:
            articles_a_voir += 1
            print(f"Article {art} : {len(manquants)}/{len(attendus)} à vérifier -> "
                  + ", ".join(manquants[:8]) + (" ..." if len(manquants) > 8 else ""))

    print(f"\nRésumé : {len(par_article)} articles, {total} chiffres contrôlés, "
          f"{manquants_total} à vérifier dans {articles_a_voir} article(s).")


if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--sortie" in argv:
        i = argv.index("--sortie")
        sys.stdout = open(argv[i + 1], "w", encoding="utf-8")
        del argv[i:i + 2]
    main(argv[0] if argv else PDF)