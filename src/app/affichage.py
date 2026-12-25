"""Fonctions d'affichage de l'interface (sans Streamlit, donc faciles a tester)."""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

CORPUS = Path("data/processed/code_irpp_is_2026.jsonl")

EXEMPLES = [
    "Quel est le taux de l'impôt sur les sociétés ?",
    "Je suis salarié. Avant quelle date dois-je déposer ma déclaration annuelle de revenus ?",
    "Je prends en charge mon père âgé. Ai-je droit à une déduction ?",
    "Mon restaurant doit-il avoir une caisse enregistreuse ?",
    "Que dit l'article 44 bis du code ?",
    "Quel est le taux de la TVA en Tunisie ?",
]

MESSAGE_INCONNU = (
    "**Je ne sais pas répondre à cette question.** L'information ne figure pas dans le "
    "Code de l'IRPP et de l'IS (édition 2026) que j'ai à ma disposition."
)
CONSEIL_INCONNU = (
    "Vous pouvez reformuler la question, ou citer un article (par exemple « Que dit l'article 49 ? »). "
    "Ne sont pas couverts : la TVA, les droits d'enregistrement, le droit de timbre, "
    "les autres éditions du Code et les textes hors fiscalité."
)
MESSAGE_PARTIEL = (
    "Réponse **partielle** : le Code ne permet de répondre qu'à une partie de la question."
)
MESSAGE_ERREUR = (
    "Une erreur technique est survenue : je n'ai pas pu produire de réponse fiable. "
    "Réessayez ou reformulez la question."
)
AVERTISSEMENT = (
    "Information tirée du texte du Code, à titre indicatif. Elle ne remplace pas l'avis d'un professionnel."
)


def statut_reponse(res: Dict[str, Any]) -> str:
    """'reponse', 'partielle', 'inconnu' ou 'erreur'."""
    if (res.get("reponse") or "").startswith("Je n'ai pas pu produire"):
        return "erreur"
    if not res.get("information_trouvee"):
        return "inconnu"
    if res.get("reponse_complete") is False:
        return "partielle"
    return "reponse"


def echapper(texte: str) -> str:
    """Empêche Streamlit d'interpréter les '$' comme des formules."""
    return (texte or "").replace("$", "\\$")


def libelle_pages(pages: List[int]) -> str:
    pages = sorted(set(pages or []))
    if not pages:
        return "page inconnue"
    if len(pages) == 1:
        return f"p. {pages[0]}"
    return f"p. {pages[0]}-{pages[-1]}"


def libelle_source(source: Dict[str, Any]) -> str:
    return f"Article {source.get('article')} ({libelle_pages(source.get('pages'))})"


def sources_uniques(sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Une ligne par article et par pages, dans l'ordre d'apparition."""
    vues, out = set(), []
    for s in sources or []:
        cle = (str(s.get("article")), tuple(s.get("pages") or []))
        if cle not in vues:
            vues.add(cle)
            out.append(s)
    return out


def charger_corpus(chemin: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    """Index {identifiant court -> passage}, par exemple 'art44bis/1'."""
    chemin = Path(chemin or CORPUS)
    out: Dict[str, Dict[str, Any]] = {}
    if not chemin.exists():
        return out
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        if ligne.strip():
            p = json.loads(ligne)
            out[p["id"].split("2026/")[-1]] = p
    return out


def extraits_cites(res: Dict[str, Any], corpus: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Texte du Code correspondant aux sources citées, pour l'affichage 'Voir le texte'."""
    out = []
    for s in sources_uniques(res.get("sources", [])):
        passages = [corpus[i] for i in (s.get("passage_id") or "").split(", ") if i in corpus]
        if not passages:
            continue
        notes = [n for p in passages for n in p.get("notes_bas_de_page", [])]
        out.append({
            "titre": libelle_source(s),
            "texte": " ".join(p["texte"] for p in passages),
            "notes": notes,
        })
    return out


def message_quota(erreur: Exception) -> str:
    texte = str(erreur)
    if isinstance(erreur, KeyError) and "GROQ_API_KEY" in texte:
        return "La clé GROQ_API_KEY est introuvable : vérifiez le fichier .env à la racine du projet."
    if "limite" in texte.lower() or "rate" in texte.lower():
        return ("Le service de génération (Groq, offre gratuite) a atteint sa limite d'utilisation. "
                "Réessayez dans quelques minutes, ou demain si la limite journalière est atteinte.")
    return f"Erreur du service de génération : {texte}"