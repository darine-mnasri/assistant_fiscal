"""Génération de la réponse avec Groq, à partir des passages retrouvés.

Usage :
    from src.generation.generateur import creer_generateur
    gen = creer_generateur()
    resultat = gen.repondre("Quel est le taux de l'impôt sur les sociétés ?")
    print(resultat["reponse"], resultat["sources"])
"""

import json
import logging
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import yaml
from langchain_core.documents import Document

from src.retrieval.langchain_retriever import (
    QdrantLangChainRetriever,
    create_retriever,
    extraire_article,
)

logger = logging.getLogger(__name__)

# Limite du contexte envoyé au modèle (environ 4 000 tokens).
# Groq (offre gratuite) : 8 000 tokens par minute pour gpt-oss-120b, prompt + réponse.
MAX_CARACTERES_CONTEXTE = 13000
TPM_LIMITE = 7000          # marge de sécurité sous les 8 000
CARACTERES_PAR_TOKEN = 3.3  # estimation prudente pour du texte français

PROMPT_SYSTEME = """Tu es un assistant spécialisé dans le Code de l'impôt sur le revenu des personnes physiques et de l'impôt sur les sociétés (Tunisie, édition 2026).

RÈGLES STRICTES
1. Réponds UNIQUEMENT à partir des extraits fournis. N'utilise aucune autre connaissance.
2. Si les extraits ne contiennent pas l'information demandée, ne devine pas : mets "information_trouvee" à false et réponds que l'information ne figure pas dans les extraits.
3. Respecte exactement les chiffres, taux, dates et conditions des extraits. Mentionne les exceptions et taux réduits qui s'y trouvent.
4. Si un extrait indique "(Abrogé ...)" ou si son statut est "abrogé", dis que la disposition est abrogée.
5. Réponds en français, de façon claire et courte.
6. Indique dans "extraits_utilises" les numéros des extraits sur lesquels ta réponse s'appuie. N'écris JAMAIS le mot "extrait" ni un numéro d'extrait dans le champ "reponse".
7. Rattache chaque taux, montant ou délai à la situation exacte à laquelle il s'applique. Ne mélange pas des règles qui concernent des opérations différentes (par exemple honoraires et achats de marchandises).
8. Réponds à ce qui est demandé, sans digression. Donne la règle qui répond à la question ; mentionne les exceptions et taux réduits qui s'appliquent directement à ce même sujet (même impôt, même type de revenu ou d'opération), mais n'ajoute pas les règles qui concernent d'autres sujets. Quand la question porte sur "le taux" ou "le montant" et que les extraits prévoient des cas particuliers, donne la règle générale et signale en une phrase qu'il existe des cas particuliers.
9. Pour les délais et les dates, reprends les termes exacts du texte (par exemple "les vingt-huit premiers jours du mois suivant") et ne change pas le mois de référence.
10. Si l'article fourni est signalé comme partiel, précise que ta réponse porte seulement sur la partie fournie.
11. Vérifie que les extraits traitent exactement du sujet de la question. Si un extrait traite d'un sujet voisin mais différent (autre procédure, autre régime, autre impôt, autre situation), n'en tire pas de réponse : dis que l'information ne figure pas et mets "information_trouvee" à false.
12. Si la question comporte plusieurs parties et que les extraits ne permettent de répondre qu'à une partie, réponds à cette partie, indique clairement ce qui manque, et mets "reponse_complete" à false.
13. Le corpus est uniquement le Code IRPP/IS, édition 2026. Si la question demande explicitement le contenu d'une autre édition du Code ou d'une autre loi (par exemple "l'édition 2025", "la loi de finances 2027"), mets "information_trouvee" à false et indique que seule l'édition 2026 est disponible. Ne présente jamais le contenu des extraits comme celui d'une autre année ou d'une autre loi. Une date future qui figure dans les extraits (par exemple un taux applicable à partir de 2027) peut être citée telle quelle.

FORMAT DE SORTIE : un seul objet JSON, sans texte autour :
{"information_trouvee": true ou false, "reponse_complete": true ou false, "reponse": "...", "extraits_utilises": [1, 2]}

"information_trouvee" vaut true si tu réponds au moins à une partie de la question, false si aucune information utile n'est dans les extraits."""


RE_PARAGRAPHE = re.compile(
    r"\bparagraphes?\s+([IVX]+)\b(?!\s+(?:bis|ter|quater|quinquies))", re.IGNORECASE
)


def extraire_paragraphe(question: str) -> Optional[str]:
    """"paragraphe III de l'article 52" -> "III" (sans suffixe bis/ter), sinon None."""
    m = RE_PARAGRAPHE.search(question)
    return m.group(1).upper() if m else None


def filtrer_paragraphe(docs: List[Document], paragraphe: str) -> List[Document]:
    """Garde les passages qui appartiennent au paragraphe demandé (début "III." ou "III-")."""
    motif = re.compile(rf"^{paragraphe}[\.\-]\s")
    return [d for d in docs if motif.match(d.page_content)]


def trier_et_dedoublonner(docs: List[Document]) -> List[Document]:
    """Regroupe par article (dans l'ordre d'apparition) et ordonne par passage."""
    ordre_articles: List[str] = []
    for d in docs:
        a = str(d.metadata.get("article"))
        if a not in ordre_articles:
            ordre_articles.append(a)
    vus = set()
    resultat = []
    for a in ordre_articles:
        du_meme = [d for d in docs if str(d.metadata.get("article")) == a]
        du_meme.sort(key=lambda d: d.metadata.get("passage") or 0)
        for d in du_meme:
            if d.metadata["id"] not in vus:
                vus.add(d.metadata["id"])
                resultat.append(d)
    return resultat


def _pages(meta: Dict[str, Any]) -> str:
    pages = meta.get("pages") or []
    if not pages:
        return "?"
    return str(pages[0]) if len(pages) == 1 else f"{pages[0]}-{pages[-1]}"


RE_AMORCE = re.compile(r" \[\.\.\.\] ")


def retirer_amorce(texte: str) -> Tuple[str, Optional[str]]:
    """Sépare l'amorce "I. ... [...] " ajoutée au début des passages de continuation.

    Renvoie (texte sans amorce, amorce) ou (texte, None) s'il n'y en a pas.
    """
    m = RE_AMORCE.search(texte[:260])
    if not m:
        return texte, None
    return texte[m.end():], texte[: m.start()]


def texte_pour_modele(doc: Document, precedent: Optional[Document]) -> str:
    """Texte d'un passage sans l'amorce de rappel, qui mélange les alinéas.

    Si le passage précédent du même article est juste avant dans le contexte,
    le texte se lit à la suite. Sinon on garde seulement le numéro de paragraphe.
    """
    texte = doc.page_content
    if (doc.metadata.get("passage") or 1) <= 1:
        return texte
    sans_amorce, amorce = retirer_amorce(texte)
    if amorce is None:
        return texte
    if (
        precedent is not None
        and str(precedent.metadata.get("article")) == str(doc.metadata.get("article"))
        and precedent.metadata.get("passage") == doc.metadata.get("passage") - 1
    ):
        return sans_amorce
    num = re.match(r"([IVX]+)\.", amorce)
    marque = f"[suite du paragraphe {num.group(1)}] " if num else "[suite de l'article] "
    return marque + sans_amorce


def grouper(docs: List[Document]) -> List[List[Document]]:
    """Regroupe les passages qui se suivent dans un même article (n, n+1, n+2...)."""
    groupes: List[List[Document]] = []
    for d in docs:
        if groupes:
            dernier = groupes[-1][-1]
            if (
                str(dernier.metadata.get("article")) == str(d.metadata.get("article"))
                and dernier.metadata.get("passage") is not None
                and d.metadata.get("passage") == dernier.metadata["passage"] + 1
            ):
                groupes[-1].append(d)
                continue
        groupes.append([d])
    return groupes


def construire_contexte(docs: List[Document]) -> Tuple[str, List[List[Document]]]:
    """Met en forme les passages en extraits numérotés.

    Les passages consécutifs d'un même article forment UN extrait continu
    (un alinéa coupé entre deux passages se lit d'une traite).
    Renvoie (contexte, groupes de passages réellement inclus).
    """
    blocs: List[str] = []
    inclus: List[List[Document]] = []
    total = 0
    for i, groupe in enumerate(grouper(docs), start=1):
        parts: List[str] = []
        gardes: List[Document] = []
        for k, d in enumerate(groupe):
            texte = texte_pour_modele(d, groupe[k - 1] if k > 0 else None)
            if total + len(texte) > MAX_CARACTERES_CONTEXTE and (blocs or parts):
                break
            parts.append(texte)
            gardes.append(d)
            total += len(texte)
        if not gardes:
            break
        m = gardes[0].metadata
        pages = sorted({p for d in gardes for p in (d.metadata.get("pages") or [])})
        pages_txt = "?" if not pages else (str(pages[0]) if len(pages) == 1 else f"{pages[0]}-{pages[-1]}")
        bloc = (
            f"[Extrait {i}] Article {m.get('article')} "
            f"(page {pages_txt}, statut : {m.get('statut')})\n" + " ".join(parts)
        )
        for d in gardes:
            for n in d.metadata.get("notes_bas_de_page") or []:
                bloc += f"\nNOTE : {n}"
        blocs.append(bloc)
        inclus.append(gardes)
        if len(gardes) < len(groupe):
            logger.warning("Contexte tronqué dans l'article %s", m.get("article"))
            break
    return "\n\n".join(blocs), inclus


def extraire_json(texte: str) -> Optional[Dict[str, Any]]:
    """Extrait le premier objet JSON d'une réponse (tolère du texte autour)."""
    debut, fin = texte.find("{"), texte.rfind("}")
    if debut == -1 or fin <= debut:
        return None
    try:
        return json.loads(texte[debut : fin + 1])
    except json.JSONDecodeError:
        return None



def duree_attente(msg: str) -> Optional[float]:
    """Durée "try again in 1h2m3.5s" / "12m30s" / "20s" renvoyée par Groq, en secondes."""
    m = re.search(r"try again in\s*((?:\d+(?:\.\d+)?[hms]\s*)+)", msg)
    if not m:
        return None
    total = 0.0
    for val, unite in re.findall(r"(\d+(?:\.\d+)?)([hms])", m.group(1)):
        total += float(val) * {"h": 3600, "m": 60, "s": 1}[unite]
    return total + 1


class Generateur:
    def __init__(
        self,
        retriever: QdrantLangChainRetriever,
        client: Any,
        modele: str,
        temperature: float = 0.0,
        max_tokens: int = 1200,
        tpm_limite: int = TPM_LIMITE,
        nb_voisins: int = 3,
    ):
        self.retriever = retriever
        self.client = client
        self.modele = modele
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.tpm_limite = tpm_limite
        self.nb_voisins = nb_voisins
        self._cache_articles: Dict[str, List[Document]] = {}
        self._historique: List[Tuple[float, int]] = []  # (heure, tokens estimés)

    def _attendre_budget(self, tokens: int) -> None:
        """Attend si l'envoi dépasserait le budget de tokens de la dernière minute."""
        while True:
            maintenant = time.time()
            self._historique = [(t, n) for t, n in self._historique if maintenant - t < 60]
            deja = sum(n for _, n in self._historique)
            if deja + tokens <= self.tpm_limite or not self._historique:
                break
            attente = 60 - (maintenant - self._historique[0][0]) + 1
            logger.info("Limite de débit : attente de %.0f s", attente)
            time.sleep(max(attente, 1))
        self._historique.append((time.time(), tokens))

    def _appeler_llm(self, messages: List[Dict[str, str]]) -> str:
        nb_car = sum(len(m["content"]) for m in messages)
        tokens = int(nb_car / CARACTERES_PAR_TOKEN) + self.max_tokens
        if tokens > self.tpm_limite:
            raise ValueError(
                f"Requête trop grande ({tokens} tokens estimés, limite {self.tpm_limite}) : "
                "réduire MAX_CARACTERES_CONTEXTE."
            )
        self._attendre_budget(tokens)

        params = dict(
            model=self.modele,
            messages=messages,
            temperature=self.temperature,
            max_completion_tokens=self.max_tokens,
            reasoning_effort="low",
        )
        for essai in range(6):
            try:
                rep = self.client.chat.completions.create(**params)
                return rep.choices[0].message.content or ""
            except Exception as e:
                msg = str(e).lower()
                if "reasoning" in msg and "reasoning_effort" in params:
                    params.pop("reasoning_effort")  # paramètre refusé par le modèle
                    continue
                if "rate_limit" in msg or "429" in msg:
                    attente = duree_attente(msg)
                    if attente is None:
                        attente = 20
                    if attente > 180:
                        # limite journalière : inutile d'attendre dans le script
                        raise RuntimeError(
                            f"Groq : limite atteinte, nouvel essai possible dans {attente / 60:.0f} min. "
                            f"Message Groq : {str(e)[:400]}"
                        )
                    logger.warning("Limite Groq atteinte, nouvel essai dans %.0f s (%s)", attente, str(e)[:160])
                    time.sleep(attente)
                    continue
                raise
        raise RuntimeError("Groq : échec après plusieurs essais (limite de débit ?)")

    def recuperer_passages(self, question: str) -> List[Document]:
        """Passages pour le contexte. Article cité : l'article entier."""
        article = extraire_article(question)
        if article:
            docs = self.retriever.passages_article(article)
            if docs:
                paragraphe = extraire_paragraphe(question)
                if paragraphe:
                    docs_paragraphe = filtrer_paragraphe(docs, paragraphe)
                    if docs_paragraphe:
                        return docs_paragraphe
                return docs
        docs = self.retriever.invoke(question)
        return self.ajouter_voisins(docs)

    def _passages_de(self, article: str) -> List[Document]:
        if article not in self._cache_articles:
            self._cache_articles[article] = self.retriever.passages_article(article)
        return self._cache_articles[article]

    def ajouter_voisins(self, docs: List[Document]) -> List[Document]:
        """Ajoute le passage précédent et le suivant du meilleur passage de chacun des
        `nb_voisins` premiers articles distincts.

        Un alinéa coupé entre deux passages (ex. "g) 1,5 % des :" puis la liste)
        est ainsi fourni en entier au modèle.
        """
        if self.nb_voisins <= 0:
            return docs
        ajoutes = list(docs)
        vus_articles: List[str] = []
        for d in docs:
            article = str(d.metadata.get("article"))
            if article in vus_articles:
                continue
            vus_articles.append(article)
            if len(vus_articles) > self.nb_voisins:
                break
            numero = d.metadata.get("passage")
            if numero is None:
                continue
            for voisin in self._passages_de(article):
                if voisin.metadata.get("passage") in (numero - 1, numero + 1):
                    ajoutes.append(voisin)
        return trier_et_dedoublonner(ajoutes)

    def _obtenir_json(self, messages: List[Dict[str, str]]) -> Dict[str, Any]:
        """Appelle le modèle ; si la sortie n'est pas un JSON exploitable, redemande une fois.

        Après deux échecs le générateur s'abstient (information_trouvee = False) :
        on n'affiche jamais à l'utilisateur un texte technique du modèle.
        """
        rappel = {
            "role": "user",
            "content": "Ta réponse précédente n'était pas exploitable. Réponds uniquement par l'objet JSON demandé, "
                       "avec les clés information_trouvee, reponse_complete, reponse, extraits_utilises.",
        }
        for essai in range(2):
            brut = self._appeler_llm(messages if essai == 0 else messages + [rappel])
            parsed = extraire_json(brut)
            if (
                isinstance(parsed, dict)
                and isinstance(parsed.get("reponse"), str)
                and parsed.get("reponse").strip()
                and ("information_trouvee" in parsed or parsed.get("extraits_utilises"))
            ):
                return parsed
            logger.warning("Sortie du modèle non exploitable (essai %d) : %r", essai + 1, (brut or "")[:120])
        return {
            "information_trouvee": False,
            "reponse_complete": False,
            "reponse": "Je n'ai pas pu produire une réponse fiable à cette question.",
            "extraits_utilises": [],
            "erreur_format": True,
        }

    def repondre(self, question: str) -> Dict[str, Any]:
        docs = self.recuperer_passages(question)
        contexte, groupes = construire_contexte(docs)
        docs_inclus = [d for g in groupes for d in g]
        tronque = len(docs_inclus) < len(docs)
        if tronque:
            contexte += (
                f"\n\n[ATTENTION : article partiel, seuls {len(docs_inclus)} passages sur "
                f"{len(docs)} sont fournis]"
            )
        messages = [
            {"role": "system", "content": PROMPT_SYSTEME},
            {
                "role": "user",
                "content": f"EXTRAITS DU CODE :\n\n{contexte}\n\nQUESTION : {question}",
            },
        ]
        parsed = self._obtenir_json(messages)
        parsed.setdefault("reponse_complete", True)
        if parsed.get("information_trouvee") is None and parsed.get("extraits_utilises"):
            parsed["information_trouvee"] = True  # le modèle a oublié la clé mais a cité des extraits

        utilises = [n for n in parsed.get("extraits_utilises", []) if isinstance(n, int)]
        sources = []
        for n in utilises:
            if 1 <= n <= len(groupes):
                g = groupes[n - 1]
                pages = sorted({p for d in g for p in (d.metadata.get("pages") or [])})
                sources.append(
                    {"extrait": n, "article": g[0].metadata.get("article"), "pages": pages,
                     "passage_id": ", ".join(d.metadata.get("id", "").split("2026/")[-1] for d in g)}
                )
        return {
            "question": question,
            "information_trouvee": parsed.get("information_trouvee"),
            "reponse_complete": parsed.get("reponse_complete"),
            "reponse": parsed.get("reponse", ""),
            "sources": sources,
            "passages_fournis": [d.metadata.get("id") for d in docs_inclus],
            "contexte_tronque": tronque,
        }


def creer_generateur(
    retriever: Optional[QdrantLangChainRetriever] = None,
    config_path: str = "config/models.yaml",
) -> Generateur:
    from dotenv import load_dotenv
    from groq import Groq

    load_dotenv(override=True)
    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)["generator"]

    if retriever is None:
        retriever = create_retriever(top_k=5)
    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    return Generateur(
        retriever=retriever,
        client=client,
        modele=cfg["name"],
        temperature=cfg.get("temperature", 0),
    )