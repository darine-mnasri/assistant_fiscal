"""Vérification d'une réponse par inférence textuelle (NLI).

Principe : pour chaque phrase de la réponse (l'hypothèse), on cherche dans les
passages sources (la prémisse) la fenêtre de texte qui la soutient le mieux.
  - p_entail  : probabilité que la prémisse implique la phrase (plus haut = mieux)
  - p_contra  : probabilité que la prémisse contredise la phrase
Un contrôle déterministe complète le NLI : chaque nombre cité dans la phrase
doit figurer dans les passages (les modèles NLI sont faibles sur les chiffres).
"""
import re
import unicodedata
from typing import Callable, Dict, List, Optional, Sequence

RE_NOTE = re.compile(r"\((?:Modifié|Modifie|Ajouté|Ajoute|Complété|Remplacé)[^)]*\)")
RE_AMORCE = re.compile(r"\[\.\.\.\]")
RE_NOMBRE = re.compile(r"\d+(?:[ \u202f\u00a0]\d{3})*(?:[,.]\d+)?")


def nettoyer_premisse(texte: str) -> str:
    """Retire les mentions de modification de loi, qui n'aident pas le NLI."""
    texte = RE_NOTE.sub(" ", texte)
    texte = RE_AMORCE.sub(" ", texte)
    return re.sub(r"\s+", " ", texte).strip()


def decouper_phrases(texte: str) -> List[str]:
    """Phrases de la réponse. On coupe aussi sur ';' : les longues énumérations
    (taux par catégorie) cachent les erreurs si on les juge d'un bloc."""
    texte = re.sub(r"\s+", " ", texte.strip())
    morceaux = re.split(r"(?<=[.!?])\s+(?=[A-ZÉÈÀÂÊÎÔÛÇ0-9«\"(])|(?<=;)\s+", texte)
    phrases = []
    for m in morceaux:
        m = m.strip()
        if len(m) >= 12:
            phrases.append(m)
        elif phrases:
            phrases[-1] += " " + m
    return phrases


RE_META = re.compile(
    r"^(?:Le|La|L['’])\s*(?:paragraphe|article|alinéa)\s[^,.:;]{0,70}?"
    r"\b(?:stipule|prévoit|dispose|dit|indique|précise|énonce)\s+que\s+", re.I)
DETERMINANTS_INTERDITS_DEBUT = ("de ", "d'", "d’", "du ", "des ")
RE_TAUX_POUR = re.compile(r"^(?P<taux>\d+(?:[.,]\d+)?\s?%)\s+pour\s+(?P<liste>.+?)\.?$")


def _decouper_liste(liste: str) -> List[str]:
    """Sépare 'A, B, C et D' en éléments, sans couper à l'intérieur des parenthèses."""
    protege: List[str] = []

    def garder(m):
        protege.append(m.group(0))
        return f"§{len(protege) - 1}§"

    texte = re.sub(r"\([^)]*\)", garder, liste)
    morceaux = re.split(r",\s+|\s+et\s+|\s+ainsi que\s+(?:pour\s+)?", texte)
    sortie = []
    for m in morceaux:
        m = re.sub(r"§(\d+)§", lambda x: protege[int(x.group(1))], m).strip(" .")
        if m and m.lower() != "etc":
            sortie.append(m)
    return sortie


def atomiser(phrase: str) -> List[str]:
    """Transforme une phrase en faits simples quand c'est sûr.
    - retire une introduction courte avant ':' ("Il existe des taux réduits : ...")
    - '35 % pour A, B, C et D' devient un fait par élément, à condition que chaque élément
      soit un groupe nominal d'au moins deux mots (sinon on garde la phrase entière).
    Les phrases qui ne suivent pas ce modèle sont renvoyées telles quelles."""
    texte = re.sub(r"^(?:et|ou)\s+", "", phrase.strip().rstrip(";").strip())
    texte = RE_META.sub("", texte)
    texte = texte[:1].upper() + texte[1:] if texte else texte
    if ":" in texte[:70]:
        avant, apres = texte.split(":", 1)
        if len(avant.split()) <= 8 and apres.strip() and not re.search(r"\d", avant):
            texte = apres.strip()
    m = RE_TAUX_POUR.match(texte)
    if not m:
        return [texte]
    elements = _decouper_liste(m.group("liste"))
    valides = len(elements) >= 3 and all(
        len(e.split()) >= 2 and not e.lower().startswith(DETERMINANTS_INTERDITS_DEBUT) for e in elements
    )
    if not valides:
        return [f"Le taux est de {m.group('taux')} pour {m.group('liste').rstrip('.')}."]
    return [f"Le taux est de {m.group('taux')} pour {e}." for e in elements]


def _entete_amont(texte: str, position: int) -> str:
    """Dernier intitulé de liste ('3- 35%, et ce, pour :') qui précède `position`.
    Dans les longues énumérations du Code, l'intitulé qui porte le taux est loin des éléments
    de fin de liste : sans lui, une fenêtre ne dit plus à quel taux ces éléments se rapportent."""
    avant = texte[:position]
    c = avant.rfind(":")
    if c < 0:
        return ""
    debut = max(avant.rfind(". ", 0, c), avant.rfind(";", 0, c), c - 160, 0)
    entete = avant[debut:c + 1].lstrip(" .;")
    marques = list(re.finditer(r"\b\d+\s?-\s", entete))
    if marques:  # garde l'intitulé numéroté le plus proche : "3- 35%, et ce, pour :"
        entete = entete[marques[-1].start():]
    return entete if len(entete.split()) <= 30 else " ".join(entete.split()[-30:])


def fenetres(texte: str, mots: int = 170, pas: int = 110) -> List[str]:
    """Découpe une prémisse longue en fenêtres de ~170 mots qui se chevauchent.
    Chaque fenêtre (sauf la première) est précédée de l'intitulé de liste le plus proche."""
    tokens = texte.split()
    if len(tokens) <= mots:
        return [texte] if tokens else []
    # positions (en caractères) du début de chaque mot
    positions, curseur = [], 0
    for t in tokens:
        curseur = texte.index(t, curseur)
        positions.append(curseur)
        curseur += len(t)
    sortie = []
    debut = 0
    while True:
        corps = " ".join(tokens[debut:debut + mots])
        if debut > 0:
            entete = _entete_amont(texte, positions[debut])
            if entete and entete not in corps:
                corps = entete + " " + corps
        sortie.append(corps)
        if debut + mots >= len(tokens):
            break
        debut += pas
    return sortie


RE_MILLE = re.compile(r"(\d+)\s*mille\b", re.I)
RE_REF_ARTICLE = re.compile(r"\b(?:articles?|art\.?|paragraphes?|alin[ée]as?)\s+\d+(?:\s+(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?(?:\s*(?:,|et|ou)\s+\d+)*", re.I)


def _preparer(texte: str) -> str:
    """Écritures équivalentes d'un même nombre : '10 mille' -> '10000', '150.000' -> '150000'.
    Les références d'article ('article 61', 'paragraphe III') ne sont pas des montants."""
    texte = RE_REF_ARTICLE.sub(" ", texte)
    texte = RE_MILLE.sub(lambda m: str(int(m.group(1)) * 1000), texte)
    texte = re.sub(r"(?<=\d)\.(?=\d{3}(?!\d))", "", texte)
    return texte


def _normaliser_nombre(s: str) -> str:
    s = re.sub(r"[ \u202f\u00a0]", "", s).replace(",", ".")
    return s.rstrip(".")


def _nombres(texte: str) -> List[str]:
    return [_normaliser_nombre(m.group(0)) for m in RE_NOMBRE.finditer(_preparer(texte))]


def nombres_absents(phrase: str, premisse_complete: str) -> List[str]:
    """Nombres de la phrase qui n'apparaissent pas dans les passages sources."""
    presents = set(_nombres(premisse_complete))
    # "vingt-huit", "trois mois"... ne sont pas des chiffres : seuls les chiffres sont contrôlés
    return sorted({n for n in _nombres(phrase) if n not in presents})


def _mots(texte: str) -> set:
    t = unicodedata.normalize("NFD", texte.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return {m for m in re.findall(r"[a-z0-9]+", t) if len(m) > 3 or m.isdigit()}


def fenetres_pertinentes(phrase: str, toutes: List[str], k: int = 6) -> List[str]:
    """Garde les k fenêtres qui partagent le plus de mots (et de nombres) avec la phrase.
    Évite de passer au NLI les dizaines de fenêtres sans rapport d'un long article."""
    cible = _mots(phrase)
    if not cible or len(toutes) <= k:
        return toutes
    nombres = set(_nombres(phrase))

    def score(f: str) -> float:
        mots = _mots(f)
        recouvrement = len(cible & mots) / len(cible)
        bonus = 0.3 * len(nombres & set(_nombres(f))) / max(1, len(nombres)) if nombres else 0.0
        return recouvrement + bonus

    return sorted(toutes, key=score, reverse=True)[:k]


class VerificateurNLI:
    """Enveloppe du modèle mDeBERTa. `scorer` permet d'injecter un faux modèle (tests)."""

    def __init__(self, nom_modele: str = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7",
                 scorer: Optional[Callable[[List[str], List[str]], List[Dict[str, float]]]] = None,
                 taille_lot: int = 16):
        self.taille_lot = taille_lot
        self._scorer = scorer
        self.nom_modele = nom_modele
        self._tok = self._modele = None
        self._ids: Dict[str, int] = {}

    def _charger(self):
        if self._modele is not None:
            return
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self._torch = torch
        self._tok = AutoTokenizer.from_pretrained(self.nom_modele)
        self._modele = AutoModelForSequenceClassification.from_pretrained(self.nom_modele).eval()
        # On lit les étiquettes dans la config du modèle plutôt que de supposer l'ordre.
        for i, nom in self._modele.config.id2label.items():
            self._ids[nom.lower()] = int(i)
        for requis in ("entailment", "contradiction"):
            if requis not in self._ids:
                raise RuntimeError(f"Étiquette '{requis}' absente : {self._modele.config.id2label}")

    def scorer_paires(self, premisses: List[str], hypotheses: List[str]) -> List[Dict[str, float]]:
        if self._scorer is not None:
            return self._scorer(premisses, hypotheses)
        self._charger()
        torch = self._torch
        sortie: List[Dict[str, float]] = []
        for i in range(0, len(premisses), self.taille_lot):
            p = premisses[i:i + self.taille_lot]
            h = hypotheses[i:i + self.taille_lot]
            enc = self._tok(p, h, return_tensors="pt", padding=True,
                            truncation="only_first", max_length=512)
            with torch.no_grad():
                probas = torch.softmax(self._modele(**enc).logits, dim=-1)
            for ligne in probas:
                sortie.append({
                    "entailment": float(ligne[self._ids["entailment"]]),
                    "contradiction": float(ligne[self._ids["contradiction"]]),
                })
        return sortie

    def verifier(self, reponse: str, passages: Sequence[str],
                 seuil_entail: float = 0.5, seuil_contra: float = 0.5,
                 atomiser_faits: bool = True) -> List[Dict]:
        """Une entrée par fait. statut :
          soutenu       : une fenêtre du texte implique le fait (p_entail >= seuil)
          contredit     : aucune fenêtre ne l'implique et l'une d'elles le contredit (p_contra > seuil)
          non confirmé  : aucune fenêtre ne l'implique, aucune ne le contredit
        Un nombre du fait absent des passages est signalé à part (nombres_absents)."""
        premisses = [nettoyer_premisse(p) for p in passages]
        fen: List[str] = []
        for p in premisses:
            fen.extend(fenetres(p, mots=200, pas=130))
        texte_complet = " ".join(premisses)

        faits: List[str] = []
        for phrase in decouper_phrases(reponse):
            faits.extend(atomiser(phrase) if atomiser_faits else [phrase])

        resultats = []
        for fait in faits:
            if not fen:
                resultats.append({"phrase": fait, "p_entail": 0.0, "p_contra": 0.0, "statut": "non confirmé",
                                  "nombres_absents": _nombres(fait), "fenetre": ""})
                continue
            retenues = fenetres_pertinentes(fait, fen, k=6)
            scores = self.scorer_paires(retenues, [fait] * len(retenues))
            meilleur = max(range(len(scores)), key=lambda k: scores[k]["entailment"])
            p_ent = scores[meilleur]["entailment"]
            p_con = max(sc["contradiction"] for sc in scores)
            if p_ent >= seuil_entail:
                statut, p_con = "soutenu", scores[meilleur]["contradiction"]
            elif p_con > seuil_contra:
                statut = "contredit"
            else:
                statut = "non confirmé"
            resultats.append({
                "phrase": fait, "p_entail": p_ent, "p_contra": p_con, "statut": statut,
                "nombres_absents": nombres_absents(fait, texte_complet),
                "fenetre": retenues[meilleur][:200],
            })
        return resultats