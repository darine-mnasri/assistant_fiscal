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
RE_FOOTNOTE = re.compile(r"^\(\d{1,2}\)\s+\S")
RE_CHAPTER = re.compile(r"^\s*CHAPITRE\s+([IVX]+)\s*$")
RE_SECTION = re.compile(r"^\s*SECTION\s+([IVX]+)\s*$")
RE_SUBSECTION = re.compile(r"^\s*SOUS\s*-?\s*SECTION\s+([IVX]+)\s*$")
RE_ARTICLE = re.compile(
    rf"^\s*(?:ARTICLE|Article)\s+(PREMIER|\d+)(?:\s*({SUFFIXES}))?\s*(?:\(\d+\))?\s*:?\s*(.*)$"
)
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

MAX_CHARS = 1800
MIN_CHARS = 350


def article_key(num: str, suffix: str | None) -> str:
    base = "1" if num.upper() == "PREMIER" else num
    return f"{base}{' ' + suffix.lower() if suffix else ''}"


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
        idx = next((i for i, l in enumerate(body) if RE_FOOTNOTE.match(l)), None)
        if idx is None:
            out.append((page, body, []))
        else:
            out.append((page, body[:idx], body[idx:]))
    return out


def clean_title(lines):
    parts = []
    for l in lines:
        s = l.strip()
        if (not s or s.startswith("(") or s.upper() != s or RE_ARTICLE.match(l)
                or RE_SECTION.match(l) or RE_SUBSECTION.match(l) or RE_CHAPTER.match(l)):
            break
        parts.append(s)
        if len(parts) == 3:
            break
    return " ".join(parts)


def split_paragraphs(text_lines):
    paras, cur = [], []
    for l in text_lines:
        if RE_ROMAN_PARA.match(l) and cur:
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
    state = {"chapitre": "", "section": "", "sous_section": ""}
    articles, current = [], None

    def close():
        nonlocal current
        if current:
            articles.append(current)
        current = None

    for page, body, notes in split_pages(lines):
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
            elif RE_SECTION.match(ln):
                close()
                state["section"] = f"Section {RE_SECTION.match(ln).group(1)} " + clean_title(body[i + 1:])
                state["sous_section"] = ""
            else:
                m = RE_ARTICLE.match(ln)
                if m:
                    close()
                    current = {
                        "article": article_key(m.group(1), m.group(2)),
                        "page_debut": page,
                        "pages": {page},
                        "hier": dict(state),
                        "lines": [m.group(3)] if m.group(3).strip() else [],
                        "notes": [],
                    }
                elif current is not None:
                    current["lines"].append(ln)
                    current["pages"].add(page)
            i += 1
        if current is not None and notes:
            current["notes"].append(" ".join(n.strip() for n in notes))
    close()

    passages = []
    for a in articles:
        raw = "\n".join(a["lines"])
        text_lines = [l for l in a["lines"]]
        paras = split_paragraphs(text_lines)
        full = re.sub(r"\s+", " ", raw).strip()
        mods = sorted({re.sub(r"\s+", " ", x).strip() for x in RE_LAW.findall(full)})
        court = len(full) < 400
        abroge = bool(re.match(r"^\(?\s*abrog", full, re.I)) or (court and "abrog" in full.lower())
        vide = court and not abroge and full.startswith("(Ajout")
        refs = set()
        for r in RE_REF.findall(full):
            for n in re.findall(rf"\d+(?:\s*(?:{SUFFIXES}))?", r):
                refs.add(re.sub(r"\s+", " ", n.strip()))
        refs.discard(a["article"])
        chemin = " > ".join(x for x in [a["hier"]["chapitre"], a["hier"]["section"],
                                          a["hier"]["sous_section"], f"Article {a['article']}"] if x)
        chunks = pack(paras) if paras else [full or "(vide)"]
        for k, c in enumerate(chunks, 1):
            passages.append({
                "id": f"{document_id}/{edition}/art{a['article'].replace(' ', '')}/{k}",
                "document_id": document_id,
                "edition": edition,
                "chapitre": a["hier"]["chapitre"],
                "section": a["hier"]["section"],
                "sous_section": a["hier"]["sous_section"],
                "article": a["article"],
                "passage": k,
                "nb_passages_article": len(chunks),
                "page_debut": a["page_debut"],
                "pages": sorted(a["pages"]),
                "statut": "abroge" if abroge else ("a_verifier" if vide else "en_vigueur"),
                "modifie_par": mods,
                "renvois": sorted(refs),
                "notes_bas_de_page": a["notes"],
                "chemin": chemin,
                "texte": c,
                "texte_indexe": f"{chemin}\n{c}",
                "hash": hashlib.sha256(c.encode("utf-8")).hexdigest()[:16],
            })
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