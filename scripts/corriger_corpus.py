"""Corrige le corpus data/processed/code_irpp_is_2026.jsonl (une seule fois, sans le regenerer).

Corrections :
  1. soft hyphen mal decode (caractere \\x02) -> "-"  (ex. "plus\\x02value" -> "plus-value")
  2. suppression de l'amorce "[...]" recopiee au debut des passages de continuation
  3. pages : retire la derniere page quand le passage n'y figure pas (verifie dans le PDF)
  4. ajout des articles abroges 16 a 20 et 67 a 69 (statut "abroge")
  5. recalcul de texte_indexe et du hash (chemin + texte + notes)

Les identifiants de passages existants ne changent pas.
Une copie de securite est ecrite : data/processed/code_irpp_is_2026.avant_correction.jsonl

Usage (depuis la racine du projet) :
    python scripts/corriger_corpus.py
"""
import copy
import hashlib
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

CORPUS = Path("data/processed/code_irpp_is_2026.jsonl")
SAUVEGARDE = Path("data/processed/code_irpp_is_2026.avant_correction.jsonl")
PDF = Path("data/raw/code_irpp_is/2026/code_irpp_is_2026.pdf")
DECALAGE = 24  # page PDF = page imprimee - 24

NOTE_EXPORT = ("(1) Conformément aux dispositions de l’article 41 LF 2019, les entreprises en activité au "
               "31 décembre 2018 et dont les revenus ou les bénéfices provenant de l’exploitation ont bénéficié "
               "des avantages fiscaux au titre de l’export continuent à bénéficier desdits avantages jusqu’au "
               "31 décembre 2020 conformément à la législation en vigueur au 31 décembre 2018.")


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", s)


def hash_passage(p):
    base = p["chemin"] + "\n" + p["texte"] + "\n" + " ".join(p.get("notes_bas_de_page", []))
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]


def indexe(p):
    notes = p.get("notes_bas_de_page", [])
    return f"{p['chemin']}\n{p['texte']}" + ("\nNotes de bas de page : " + " ".join(notes) if notes else "")


def charger_pdf():
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    doc = fitz.open(str(PDF))
    return {i + 1 + DECALAGE: norm(doc[i].get_text("text")) for i in range(len(doc))}  # cle = page imprimee


def corriger_pages(p, pages_pdf):
    """Retire de la fin de `pages` les pages ou la fin du passage ne figure pas."""
    pages = list(p["pages"])
    if len(pages) < 2:
        return False
    queue = norm(p["texte"])[-30:]
    if len(queue) < 20:
        return False
    change = False
    while len(pages) > 1:
        derniere, avant = pages[-1], pages[-2]
        if queue in pages_pdf.get(derniere, "") :
            break
        if queue in pages_pdf.get(avant, ""):
            pages.pop()
            change = True
        else:
            break  # fin a cheval sur deux pages : on ne touche a rien
    if change:
        p["pages"] = pages
    return change


def abroges(modele_16, modele_67):
    out = []
    for n in range(16, 21):
        p = copy.deepcopy(modele_16)
        p.update({
            "id": f"code_irpp_is/2026/art{n}/1", "article": str(n), "passage": 1, "nb_passages_article": 1,
            "page_debut": 42, "pages": [42], "statut": "abroge",
            "rubrique": "3. REEVALUATION DES BILANS",
            "modifie_par": ["LF 99-101"], "renvois": [], "notes_bas_de_page": [],
            "texte": f"ARTICLE {n} : abrogé. (Abrogé Art 30 LF 99-101 du 31/12/1999) (Articles de 16 à 20)",
        })
        p["chemin"] = " > ".join([x for x in [p["chapitre"], p["section"], p["sous_section"],
                                              p["rubrique"], f"Article {n}"] if x])
        out.append(p)
    for n in range(67, 70):
        p = copy.deepcopy(modele_67)
        p.update({
            "id": f"code_irpp_is/2026/art{n}/1", "article": str(n), "passage": 1, "nb_passages_article": 1,
            "page_debut": 136, "pages": [136], "statut": "abroge",
            "sous_section": "Sous-section III EXPORTATION", "rubrique": "",
            "modifie_par": ["LF 2018-56"], "renvois": [], "notes_bas_de_page": [NOTE_EXPORT],
            "texte": f"ARTICLE {n} : abrogé. (Abrogée Art 37-1 LF 2018-56 du 27/12/2018) (Articles de 67 à 69)",
        })
        p["chemin"] = " > ".join([x for x in [p["chapitre"], p["section"], p["sous_section"],
                                              f"Article {n}"] if x])
        out.append(p)
    return out


def cle_tri(p):
    m = re.match(r"(\d+)\s*(.*)", p["article"])
    suffixes = ["", "bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "nonies", "decies"]
    return (int(m.group(1)), suffixes.index(m.group(2)) if m.group(2) in suffixes else 99, p["passage"])


def main():
    if not CORPUS.exists():
        sys.exit(f"Introuvable : {CORPUS}")
    passages = [json.loads(l) for l in CORPUS.read_text(encoding="utf-8").splitlines() if l.strip()]
    if any(p["article"] in ("16", "67") for p in passages):
        sys.exit("Les articles abroges 16 et 67 existent deja : le corpus semble deja corrige. Rien a faire.")
    if not SAUVEGARDE.exists():
        shutil.copy(CORPUS, SAUVEGARDE)
        print(f"Sauvegarde : {SAUVEGARDE}")

    n_tiret = n_amorce = n_pages = 0
    pages_pdf = charger_pdf()
    for p in passages:
        t = p["texte"]
        if "\x02" in t:
            t = t.replace("\x02", "-")
            n_tiret += 1
        pos = t.find(" [...] ")
        if p["passage"] > 1 and 0 <= pos < 240:
            t = t[pos + 7:]
            n_amorce += 1
        p["texte"] = t.strip()
        p["notes_bas_de_page"] = [n.replace("\x02", "-") for n in p.get("notes_bas_de_page", [])]
        if corriger_pages(p, pages_pdf):
            p["page_debut"] = p["pages"][0]
            n_pages += 1
    modele_16 = next(p for p in passages if p["article"] == "15")
    modele_67 = next(p for p in passages if p["article"] == "66")
    passages += abroges(modele_16, modele_67)
    passages.sort(key=cle_tri)
    for p in passages:
        p["texte_indexe"] = indexe(p)
        p["hash"] = hash_passage(p)
    with CORPUS.open("w", encoding="utf-8") as f:
        for p in passages:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"tirets corriges : {n_tiret} passages | amorces retirees : {n_amorce} | pages corrigees : {n_pages}")
    print(f"articles abroges ajoutes : 8 | total : {len(passages)} passages")
    print("Etape suivante : python scripts/index_corpus.py --clear")


if __name__ == "__main__":
    main()