"""Ingestion du Code IRPP/IS : texte extrait -> passages (JSONL) avec metadonnees.

Usage :
    python parse_code.py <texte.txt> <sortie.jsonl> --document-id code_irpp_is --edition 2026

Etapes :
 1. decouper le texte par page (un numero seul sur une ligne = debut de page)
 2. separer les notes de bas de page de chaque page
 3. reperer chapitre / section / sous-section / article
 4. decouper chaque article en passages (paragraphes romains, puis taille maximale)
 5. extraire statut, lois modificatrices et renvois
"""
import argparse
import json
import re
import hashlib
from pathlib import Path

SUFFIXES = r"bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies"
RE_PAGE = re.compile(r"^\s*(\d{1,3})\s*$")
RE_FOOTNOTE = re.compile(r"^\(\d{1,2}\)(?:\s+\S|\s*$)")  # "(1) texte" ou "(1)" seul, texte a la ligne suivante
RE_CHAPTER = re.compile(r"^\s*CHAPITRE\s+([IVX]+)\s*$")
RE_SECTION = re.compile(r"^\s*SECTION\s+([IVX]+)\s*$")
RE_SUBSECTION = re.compile(r"^\s*SOUS\s*-?\s*SECTION\s+([IVX]+)\s*$")
RE_ARTICLE = re.compile(
    rf"^\s*(?:ARTICLE|Article)\s+(PREMIER|\d+)(?:\s*({SUFFIXES}))?\s*(?:\(\d+\))?\s*:?\s*(.*)$"
)
RE_HEADER_NOTE = re.compile(rf"^\s*(?:ARTICLE|Article)\s+(?:PREMIER|\d+)(?:\s*(?:{SUFFIXES}))?\s*(\(\d{{1,2}}\))")
RE_ROMAN_PARA = re.compile(r"^\s*([IVX]{1,4})\s*[\.\-–]\s+\S")
RE_LAW = re.compile(
    r"(LF\s*\d{4}-\d+|LFC\s*\d{4}-\d+|d[ée]cret-loi\s*n?°?\s*\d{4}-\d+|loi\s*n°\s*\d{2,4}-\d+)",
    re.I,
)
RE_MODIF = re.compile(r"\((?:Ajout[ée]|Modifi[ée]|Abrog[ée]|Supprim[ée])[^)]*\)", re.I)
RE_REF = re.compile(
    rf"articles?\s+(\d+(?:\s*(?:{SUFFIXES}))?(?:\s*(?:,|et|à|au)\s*\d+(?:\s*(?:{SUFFIXES}))?)*)",
    re.I,
)

RE_NOTE = re.compile(r"⟦(\d+)⟧")  # marqueur interne de renvoi, retire avant sortie
RE_SENT = re.compile(r"⟪p(\d+)⟫")  # marqueur interne de page, retire avant sortie
MAX_CHARS = 1800
MIN_CHARS = 350


def article_key(num: str, suffix: str | None) -> str:
    base = "1" if num.upper() == "PREMIER" else num
    return f"{base}{' ' + suffix.lower() if suffix else ''}"


def debut_note(body, i):
    """Vrai si la ligne i ouvre le bloc de notes de bas de page.

    Cas 1 : "(1) Decret ..." sur une seule ligne.
    Cas 2 : "(1)" seul, texte a la ligne suivante. Attention : un renvoi "(1)" seul
    peut aussi se trouver DANS le corps (le chiffre en exposant isole sur sa ligne,
    suivi de ". (Ajoute ..."). On ne le prend pour une note que si la ligne suivante
    commence par une majuscule.
    """
    ligne = body[i]
    if not RE_FOOTNOTE.match(ligne):
        return False
    if re.match(r"^\(\d{1,2}\)\s+\S", ligne):
        return True
    suivante = body[i + 1].strip() if i + 1 < len(body) else ""
    return bool(suivante) and suivante[0].isupper()


def split_pages(lines):
    """Retourne une liste de (page, lignes_corps, lignes_notes)."""
    pages, cur_page, cur = [], None, []
    for ln in lines:
        m = RE_PAGE.match(ln)
        if m:
            if cur_page is not None or cur:
                pages.append((cur_page, cur))
            cur_page, cur = int(m.group(1)), []
        else:
            cur.append(ln)
    pages.append((cur_page, cur))
    out = []
    for page, body in pages:
        idx = next((i for i, l in enumerate(body) if debut_note(body, i)), None)
        if idx is None:
            out.append((page, body, []))
        else:
            out.append((page, body[:idx], body[idx:]))
    return out


def split_notes(notes):
    """Decoupe le bloc de notes d'une page en (numero, texte)."""
    out = []
    for n in notes:
        m = re.match(r"^\s*\((\d{1,2})\)\s*(.*)$", n)
        if m:
            out.append([m.group(1), m.group(2).strip()])
        elif out and n.strip():
            out[-1][1] += " " + n.strip()
    return [(a, re.sub(r"\s+", " ", b)) for a, b in out]


RE_RUB_HAUT = re.compile(r"^\s*(?:[IVX]+|[A-Z])\s*[\.\-]\s*\S")
RE_RUB_SOUS = re.compile(r"^\s*\d+(?:\.\d+)?\s*[\.\-]?\s*\S")


def maj_rubrique(state, titre):
    """Met a jour la rubrique courante. Un titre sans numero prolonge le precedent (titre sur 2 lignes)."""
    t = titre.strip()
    if RE_RUB_HAUT.match(t):
        state["rubrique"], state["sous_rubrique"] = t, ""
    elif RE_RUB_SOUS.match(t):
        state["sous_rubrique"] = t
    elif state.get("sous_rubrique"):
        state["sous_rubrique"] += " " + t
    elif state.get("rubrique"):
        state["rubrique"] += " " + t
    else:
        state["rubrique"] = t


def est_titre_rubrique(ligne):
    """Ligne entierement en majuscules (ex. "2. DETERMINATION DU BENEFICE NET") : titre de rubrique."""
    t = ligne.strip()
    lettres = [c for c in t if c.isalpha()]
    return len(lettres) >= 8 and t == t.upper() and not RE_ARTICLE.match(t)


def retirer_titres_finaux(lines):
    """Retire de la fin d'un article les titres de rubrique qui annoncent l'article suivant."""
    cut, titres = len(lines), []
    for idx in range(len(lines) - 1, -1, -1):
        s = lines[idx].strip()
        if not s or RE_SENT.fullmatch(s):
            continue
        if est_titre_rubrique(s):
            titres.insert(0, s)
            cut = idx
        else:
            break
    while cut > 0 and (not lines[cut - 1].strip() or RE_SENT.fullmatch(lines[cut - 1].strip())):
        cut -= 1
    return (lines[:cut], titres) if titres else (lines, [])


def clean_title(lines):
    parts = []
    for l in lines:
        s = l.strip()
        if (not s or s.startswith("(") or s.upper() != s or RE_ARTICLE.match(l)
                or RE_RUB_HAUT.match(s) or RE_RUB_SOUS.match(s)
                or RE_SECTION.match(l) or RE_SUBSECTION.match(l) or RE_CHAPTER.match(l)):
            break
        parts.append(s)
        if len(parts) == 3:
            break
    return " ".join(parts)


def split_paragraphs(text_lines):
    paras, cur = [], []
    for l in text_lines:
        if RE_ROMAN_PARA.match(l) and cur and any(not RE_SENT.fullmatch(x.strip()) for x in cur):
            paras.append(cur)
            cur = []
        cur.append(l)
    if cur:
        paras.append(cur)
    return [re.sub(r"\s+", " ", " ".join(p)).strip() for p in paras if "".join(p).strip()]


def pack(paras):
    """Regroupe les petits paragraphes, decoupe les gros en gardant une amorce."""
    chunks, buf = [], ""
    for p in paras:
        if len(p) > MAX_CHARS:
            if buf:
                chunks.append(buf)
                buf = ""
            lead = p[:160].rsplit(" ", 1)[0] + " [...] "
            debut_para = len(chunks)
            sentences = re.split(r"(?<=[\.;:])\s+", p)
            piece = ""
            first = True
            for s in sentences:
                if len(piece) + len(s) > MAX_CHARS and piece:
                    chunks.append(piece if first else lead + piece)
                    first, piece = False, ""
                piece += (" " if piece else "") + s
            if piece:
                chunks.append(piece if first else lead + piece)
            # un dernier morceau qui n'est qu'une parenthese d'historique est rattache au precedent
            if len(chunks) - debut_para >= 2 and chunks[-1].startswith(lead):
                reste = chunks[-1][len(lead):].strip()
                if re.fullmatch(r"\((?:Ajout|Modifi|Abrog|Supprim|Compl|Remplac)[^()]*(?:\([^()]*\)[^()]*)*\)", reste, re.I):
                    chunks[-2] += " " + reste
                    chunks.pop()
        elif len(buf) + len(p) + 1 > MAX_CHARS and buf:
            chunks.append(buf)
            buf = p
        else:
            buf = f"{buf} {p}".strip()
    if buf:
        if chunks and len(buf) < MIN_CHARS:
            chunks[-1] += " " + buf
        else:
            chunks.append(buf)
    return chunks


def parse(path, document_id, edition):
    lines = Path(path).read_text(encoding="utf-8").split("\n")
    state = {"chapitre": "", "section": "", "sous_section": "", "rubrique": "", "sous_rubrique": ""}
    articles, current = [], None
    orphelines = []
    notes_globales = {}  # id -> "(n) texte de la note"

    def close():
        nonlocal current
        if current:
            current["lines"], titres = retirer_titres_finaux(current["lines"])
            for t in titres:
                maj_rubrique(state, t)
            articles.append(current)
        current = None

    for page, body, notes in split_pages(lines):
        page_arts = []  # (article, nb de lignes avant cette page)
        if current is not None:
            current["lines"].append(f"⟪p{page}⟫")
            page_arts.append((current, len(current["lines"])))
        i = 0
        while i < len(body):
            ln = body[i]
            if RE_CHAPTER.match(ln):
                close()
                state = {"chapitre": f"Chapitre {RE_CHAPTER.match(ln).group(1)} " + clean_title(body[i + 1:]),
                         "section": "", "sous_section": ""}
            elif RE_SUBSECTION.match(ln):
                close()
                state["sous_section"] = f"Sous-section {RE_SUBSECTION.match(ln).group(1)} " + clean_title(body[i + 1:])
                state["rubrique"] = state["sous_rubrique"] = ""
            elif RE_SECTION.match(ln):
                close()
                state["section"] = f"Section {RE_SECTION.match(ln).group(1)} " + clean_title(body[i + 1:])
                state["sous_section"] = ""
                state["rubrique"] = state["sous_rubrique"] = ""
            else:
                m = RE_ARTICLE.match(ln)
                if m:
                    close()
                    # renvoi de note colle a l'en-tete : "ARTICLE 43(1):"
                    hm = RE_HEADER_NOTE.match(ln)
                    debut_texte = ((hm.group(1) + " ") if hm else "") + m.group(3)
                    current = {
                        "article": article_key(m.group(1), m.group(2)),
                        "page_debut": page,
                        "pages": {page},
                        "hier": dict(state),
                        "lines": [f"⟪p{page}⟫"] + ([debut_texte.strip()] if debut_texte.strip() else []),
                        "notes": [],
                    }
                    page_arts.append((current, 1))
                elif current is not None:
                    current["lines"].append(ln)
                    current["pages"].add(page)
                elif est_titre_rubrique(ln) and not any(
                        ln.strip() in state[k] for k in ("chapitre", "section", "sous_section")):
                    maj_rubrique(state, ln)
            i += 1
        if notes and page_arts:
            for num, texte_note in split_notes(notes):
                marque = f"({num})"
                cible, debut_c = page_arts[-1]  # repli : dernier article de la page
                for art, debut in page_arts:
                    if marque in " ".join(art["lines"][debut:]):
                        cible, debut_c = art, debut
                        break
                nid = len(notes_globales) + 1
                notes_globales[nid] = f"{marque} {texte_note}"
                for k in range(debut_c, len(cible["lines"])):
                    if marque in cible["lines"][k]:
                        cible["lines"][k] = cible["lines"][k].replace(marque, f"{marque}⟦{nid}⟧", 1)
                        break
                else:
                    orphelines.append((cible["article"], page, marque))
    close()

    passages = []
    for a in articles:
        raw = RE_NOTE.sub("", RE_SENT.sub("", "\n".join(a["lines"])))
        text_lines = [l for l in a["lines"]]
        paras = split_paragraphs(text_lines)
        full = re.sub(r"\s+", " ", raw).strip()
        mods = sorted({re.sub(r"\s+", " ", x).strip() for x in RE_LAW.findall(full)})
        court = len(full) < 400
        abroge = bool(re.match(r"^\(?\s*abrog", full, re.I)) or (court and "abrog" in full.lower())
        # Une note d'historique "(Ajouté ...)" suivie d'un vrai texte n'est pas un article vide.
        reste = re.sub(r"^\([^)]*\)\s*", "", full).strip()
        vide = court and not abroge and full.lower().startswith("(ajout") and len(reste) < 40
        refs = set()
        for r in RE_REF.findall(full):
            for n in re.findall(rf"\d+(?:\s*(?:{SUFFIXES}))?", r):
                refs.add(re.sub(r"\s+", " ", n.strip()))
        refs.discard(a["article"])
        rubrique = " > ".join(x for x in [a["hier"].get("rubrique", ""), a["hier"].get("sous_rubrique", "")] if x)
        chemin = " > ".join(x for x in [a["hier"]["chapitre"], a["hier"]["section"],
                                          a["hier"]["sous_section"], rubrique, f"Article {a['article']}"] if x)
        chunks = pack(paras) if paras else [full or "(vide)"]
        page_courante = a["page_debut"]
        for k, c in enumerate(chunks, 1):
            pos = c.find(" [...] ")
            corps = c[pos + 7:] if 0 <= pos < 240 else c  # sans l'amorce recopiee
            marques = [int(x) for x in RE_SENT.findall(corps)]
            pages_c = sorted({page_courante, *marques})
            if marques:
                page_courante = marques[-1]
            notes_c = [notes_globales[i] for i in dict.fromkeys(int(x) for x in RE_NOTE.findall(corps))]
            c = re.sub(r"\s+", " ", RE_NOTE.sub("", RE_SENT.sub("", c))).strip()
            passages.append({
                "id": f"{document_id}/{edition}/art{a['article'].replace(' ', '')}/{k}",
                "document_id": document_id,
                "edition": edition,
                "chapitre": a["hier"]["chapitre"],
                "section": a["hier"]["section"],
                "sous_section": a["hier"]["sous_section"],
                "rubrique": rubrique,
                "article": a["article"],
                "passage": k,
                "nb_passages_article": len(chunks),
                "page_debut": pages_c[0],
                "pages": pages_c,
                "statut": "abroge" if abroge else ("a_verifier" if vide else "en_vigueur"),
                "modifie_par": mods,
                "renvois": sorted(refs),
                "notes_bas_de_page": notes_c,
                "chemin": chemin,
                "texte": c,
                "texte_indexe": f"{chemin}\n{c}" + ("\nNotes de bas de page : " + " ".join(notes_c) if notes_c else ""),
                "hash": hashlib.sha256(c.encode("utf-8")).hexdigest()[:16],
            })
    if orphelines:
        print(f"ATTENTION : {len(orphelines)} note(s) sans renvoi retrouve : {orphelines[:5]}")
    return articles, passages


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("entree")
    ap.add_argument("sortie")
    ap.add_argument("--document-id", default="code_irpp_is")
    ap.add_argument("--edition", default="2026")
    args = ap.parse_args()
    arts, pas = parse(args.entree, args.document_id, args.edition)
    with open(args.sortie, "w", encoding="utf-8") as f:
        for p in pas:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"{len(arts)} articles -> {len(pas)} passages")