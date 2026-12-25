"""Retriever LangChain utilisant Qdrant : recherche hybride (vecteurs + BM25).

Usage:
    from src.retrieval.langchain_retriever import create_retriever

    retriever = create_retriever()
    results = retriever.invoke("Qu'est-ce que la résidence ?")

Comportements :
  1. La question cite "article N"  -> recherche vectorielle limitée à cet article.
  2. Sinon, mode hybride (hybride=True) -> vecteurs + BM25 fusionnés par RRF.
  3. hybride=False -> recherche vectorielle seule.
  4. utiliser_reranker=True -> les 30 candidats sont relus et reclassés par
     le reranker bge-reranker-v2-m3 ; on garde les top_k meilleurs.
"""

import logging
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue

from .embedder import Embedder

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Détection de "article N" dans la question
# ---------------------------------------------------------------------------
SUFFIXES = (
    "bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies|"
    "undecies|duodecies|terdecies|quaterdecies|quindecies"
)
RE_ARTICLE = re.compile(
    rf"\barticles?\s+(premier|\d+)(?:\s+({SUFFIXES})\b)?", re.IGNORECASE
)


# Verbes qui montrent que la question porte sur le CONTENU de l'article ("Que dit l'article 44 ter ?")
RE_VERBE_LECTURE = re.compile(
    r"\b(?:dit|disent|prévoit|prévoient|précise|précisent|stipule|énonce|indique|dispose|contient|"
    r"établit|fixe|définit|explique|expliquer|résume|résumer|détaille)\b",
    re.IGNORECASE,
)
# Formules qui désignent l'article comme source de la réponse ("Selon l'article 40, ...")
RE_SOURCE = re.compile(
    r"(?:\bselon|\bd'après|\bd’après|\baux termes (?:de|du)|\ben vertu (?:de|du))\s+(?:les?\s+)?(?:dispositions?\s+de\s+)?"
    r"(?:l'|l’)?(?:paragraphes?\s+[IVX]+\s+de\s+(?:l'|l’))?$",
    re.IGNORECASE,
)


def extraire_article(question: str) -> Optional[str]:
    """Renvoie le numéro d'article visé par la question, ou None.

    L'article est "visé" quand la question porte sur son contenu :
      "Que dit l'article 44 ter ?"                      ->  "44 ter"
      "Que prévoit le paragraphe III de l'article 52 ?" ->  "52"
      "Selon l'article 40, quelle est la déduction ?"   ->  "40"
      "article premier"                                 ->  "1"
    Quand l'article n'est cité qu'en passant, la recherche reste normale :
      "Quel est le taux de l'avance due par les sociétés visées à l'article 4 ?"  ->  None
      "Quel est le taux de l'IS ?"                                                ->  None
    """
    m = RE_ARTICLE.search(question)
    if not m:
        return None
    avant = question[: m.start()]
    # 1. un verbe de lecture se trouve avant l'article, dans la même proposition
    proposition = re.split(r"[,;:?!.]", avant)[-1]
    cible = bool(RE_VERBE_LECTURE.search(proposition[-60:]))
    # 2. "selon / d'après / aux termes de / en vertu de l'article N"
    if not cible:
        cible = bool(RE_SOURCE.search(avant))
    # 3. le verbe suit l'article : "Qu'est-ce que l'article 51 ter prévoit ?"
    if not cible:
        apres = re.sub(r"^\s*(?:du code\s+)?", "", question[m.end():]).split(" ")[0]
        cible = bool(RE_VERBE_LECTURE.fullmatch(apres.strip(" ,?")))
    # 4. question réduite à l'article lui-même ("Article 44 ter ?")
    if not cible:
        cible = len(avant.strip()) == 0
    if not cible:
        return None
    numero = "1" if m.group(1).lower() == "premier" else m.group(1)
    if m.group(2):
        return f"{numero} {m.group(2).lower()}"
    return numero


# ---------------------------------------------------------------------------
# Tokenisation pour BM25
# ---------------------------------------------------------------------------
MOTS_VIDES = set(
    "le la les l un une des du de d et ou en au aux a à est sont ce ces cette "
    "que qui quoi quel quelle quels quelles dans par pour sur sous avec sans "
    "il elle ils elles on se s qu n ne pas plus son sa ses leur leurs y doit "
    "peut etre fait faut comment quand combien dit".split()
)


def tokeniser(texte: str) -> List[str]:
    """Minuscules, sans accents, sans mots vides, pluriels simplifiés."""
    texte = unicodedata.normalize("NFD", texte.lower())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    tokens = []
    for mot in re.findall(r"[a-z0-9]+", texte):
        if mot in MOTS_VIDES:
            continue
        if len(mot) > 3 and mot.endswith("s"):
            mot = mot[:-1]
        tokens.append(mot)
    return tokens


def fusion_rrf(listes: List[List[str]], k: int = 60) -> Dict[str, float]:
    """Reciprocal Rank Fusion : chaque liste donne 1/(k+rang) à chaque id."""
    scores: Dict[str, float] = {}
    for liste in listes:
        for rang, id_ in enumerate(liste, start=1):
            scores[id_] = scores.get(id_, 0.0) + 1.0 / (k + rang)
    return scores


class QdrantLangChainRetriever(BaseRetriever):
    """Retriever personnalisé utilisant Qdrant, BM25 et notre Embedder."""

    embedder: Embedder
    client: QdrantClient
    collection_name: str = "corpus_fiscal"
    top_k: int = 5
    score_threshold: Optional[float] = None
    hybride: bool = True
    n_candidats: int = 30
    rrf_k: int = 60
    # Reranker : chargé à la première recherche (le modèle est lourd)
    utiliser_reranker: bool = True
    reranker_nom: str = "BAAI/bge-reranker-v2-m3"
    reranker_max_longueur: int = 512
    reranker: Any = None
    # Index BM25 : construit à la première recherche hybride
    bm25: Any = None
    payloads_bm25: List[Dict[str, Any]] = []

    class Config:
        arbitrary_types_allowed = True

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: Optional[CallbackManagerForRetrieverRun] = None,
    ) -> List[Document]:
        """Recherche des documents pertinents (API LangChain interne)."""
        return self._search(query)

    def invoke(self, input: str, **kwargs) -> List[Document]:
        """Recherche des documents pertinents (API LangChain 0.2+)."""
        return self._search(input)

    # ------------------------------------------------------------------
    # BM25
    # ------------------------------------------------------------------
    def _charger_bm25(self) -> None:
        """Lit tous les passages dans Qdrant et construit l'index BM25."""
        from rank_bm25 import BM25Okapi

        payloads: List[Dict[str, Any]] = []
        offset = None
        while True:
            points, offset = self.client.scroll(
                collection_name=self.collection_name,
                limit=256,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            payloads.extend(p.payload for p in points)
            if offset is None:
                break

        # Même texte que celui utilisé pour l'embedding : chemin + texte
        corpus = [
            tokeniser(f"{p.get('chemin', '')} {p.get('texte', '')}") for p in payloads
        ]
        self.payloads_bm25 = payloads
        self.bm25 = BM25Okapi(corpus)
        logger.info(f"Index BM25 construit sur {len(payloads)} passages")

    def _candidats_bm25(self, query: str) -> List[Dict[str, Any]]:
        """Les n_candidats meilleurs passages selon BM25 (score > 0)."""
        if self.bm25 is None:
            self._charger_bm25()
        scores = self.bm25.get_scores(tokeniser(query))
        ordre = sorted(range(len(scores)), key=lambda i: -scores[i])
        return [self.payloads_bm25[i] for i in ordre[: self.n_candidats] if scores[i] > 0]

    # ------------------------------------------------------------------
    # Reranker
    # ------------------------------------------------------------------
    def _charger_reranker(self) -> None:
        from sentence_transformers import CrossEncoder

        logger.info(f"Chargement du reranker {self.reranker_nom}...")
        self.reranker = CrossEncoder(
            self.reranker_nom, max_length=self.reranker_max_longueur
        )

    def _reclasser(
        self, query: str, candidats: List[Tuple[Dict[str, Any], float]]
    ) -> List[Tuple[Dict[str, Any], float]]:
        """Reclasse les candidats avec le cross-encoder (meilleur score d'abord)."""
        if not candidats:
            return candidats
        if self.reranker is None:
            self._charger_reranker()
        paires = [
            (query, f"{p.get('chemin', '')}\n{p.get('texte', '')}") for p, _ in candidats
        ]
        scores = self.reranker.predict(paires, batch_size=8, show_progress_bar=False)
        reclasses = sorted(
            zip((p for p, _ in candidats), (float(x) for x in scores)),
            key=lambda c: -c[1],
        )
        return list(reclasses)

    # ------------------------------------------------------------------
    # Recherche
    # ------------------------------------------------------------------
    def _recherche_vecteur(self, query_vector, limite: int, filtre=None):
        return self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            limit=limite,
            with_payload=True,
            score_threshold=self.score_threshold,
            query_filter=filtre,
        )

    def _search(self, query: str) -> List[Document]:
        """Logique de recherche commune."""
        query_vector = self.embedder.embed_text(query)

        # 1. La question cite un article : on cherche uniquement dedans
        article = extraire_article(query)
        if article:
            filtre = Filter(
                must=[FieldCondition(key="article", match=MatchValue(value=article))]
            )
            resultats = self._recherche_vecteur(query_vector, self.top_k * 3, filtre)
            if resultats:
                return self._vers_documents(
                    [(r.payload, r.score) for r in resultats]
                )
            logger.info(f"Article {article} absent de l'index, recherche normale")

        # 2. Candidats : vecteurs seuls, ou hybride (vecteurs + BM25 fusionnés par RRF)
        if not self.hybride:
            resultats = self._recherche_vecteur(query_vector, self.n_candidats)
            candidats = [(r.payload, r.score) for r in resultats]
        else:
            res_vec = self._recherche_vecteur(query_vector, self.n_candidats)
            res_bm25 = self._candidats_bm25(query)

            payloads: Dict[str, Dict[str, Any]] = {}
            for r in res_vec:
                payloads[r.payload["id"]] = r.payload
            for p in res_bm25:
                payloads.setdefault(p["id"], p)

            scores = fusion_rrf(
                [[r.payload["id"] for r in res_vec], [p["id"] for p in res_bm25]],
                k=self.rrf_k,
            )
            classes = sorted(scores, key=lambda i: -scores[i])
            candidats = [(payloads[i], scores[i]) for i in classes[: self.n_candidats]]

        # 3. Reranker : relit chaque couple (question, passage) et reclasse
        if self.utiliser_reranker:
            candidats = self._reclasser(query, candidats)

        return self._vers_documents(candidats)

    # ------------------------------------------------------------------
    # Article entier (pour l'expansion parent-enfant de la génération)
    # ------------------------------------------------------------------
    def passages_article(self, article: str) -> List[Document]:
        """Tous les passages d'un article, dans l'ordre du texte."""
        filtre = Filter(
            must=[FieldCondition(key="article", match=MatchValue(value=article))]
        )
        payloads: List[Dict[str, Any]] = []
        offset = None
        while True:
            points, offset = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=filtre,
                limit=64,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            payloads.extend(p.payload for p in points)
            if offset is None:
                break
        payloads.sort(key=lambda p: p.get("passage") or 0)
        saved = self.top_k
        try:
            self.top_k = max(len(payloads), 1)
            return self._vers_documents([(p, 0.0) for p in payloads])
        finally:
            self.top_k = saved

    # ------------------------------------------------------------------
    # Conversion en Documents LangChain
    # ------------------------------------------------------------------
    def _vers_documents(self, resultats: List[Tuple[Dict[str, Any], float]]) -> List[Document]:
        documents = []
        seen_ids = set()

        for payload, score in resultats:
            passage_id = payload.get("id")

            # Dédupliquer par ID de passage
            if passage_id in seen_ids:
                continue
            seen_ids.add(passage_id)

            documents.append(
                Document(
                    page_content=payload.get("texte", ""),
                    metadata={
                        "id": passage_id,
                        "document_id": payload.get("document_id"),
                        "edition": payload.get("edition"),
                        "article": payload.get("article"),
                        "passage": payload.get("passage"),
                        "nb_passages_article": payload.get("nb_passages_article"),
                        "page_debut": payload.get("page_debut"),
                        "pages": payload.get("pages"),
                        "statut": payload.get("statut"),
                        "chemin": payload.get("chemin"),
                        "score": score,
                        "renvois": payload.get("renvois", []),
                        "notes_bas_de_page": payload.get("notes_bas_de_page", []),
                    },
                )
            )
            if len(documents) >= self.top_k:
                break

        logger.info(f"{len(documents)} documents uniques renvoyés")
        return documents


def create_retriever(
    collection_name: str = "corpus_fiscal",
    top_k: int = 5,
    score_threshold: Optional[float] = None,
    embedder: Optional[Embedder] = None,
    qdrant_client: Optional[QdrantClient] = None,
    hybride: bool = True,
    utiliser_reranker: bool = True,
) -> QdrantLangChainRetriever:
    """Factory pour créer un retriever LangChain.

    Args:
        collection_name: Nom de la collection Qdrant
        top_k: Nombre de résultats à retourner
        score_threshold: Seuil de score minimum (optionnel)
        embedder: Instance d'Embedder (créée si None)
        qdrant_client: Client Qdrant (créé si None)
        hybride: True = vecteurs + BM25 (RRF), False = vecteurs seuls
        utiliser_reranker: True = reclasse les 30 candidats avec bge-reranker-v2-m3
    """
    if embedder is None:
        logger.info("Création d'un nouvel Embedder...")
        embedder = Embedder()

    if qdrant_client is None:
        logger.info("Connexion à Qdrant en mode local...")
        qdrant_client = QdrantClient(path="./qdrant_data")

    retriever = QdrantLangChainRetriever(
        embedder=embedder,
        client=qdrant_client,
        collection_name=collection_name,
        top_k=top_k,
        score_threshold=score_threshold,
        hybride=hybride,
        utiliser_reranker=utiliser_reranker,
    )

    logger.info(
        f"Retriever créé : collection={collection_name}, top_k={top_k}, "
        f"hybride={hybride}, reranker={utiliser_reranker}"
    )
    return retriever


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    print("Test du retriever hybride...")
    retriever = create_retriever(top_k=3)

    query = "Qu'est-ce que la résidence habituelle en Tunisie ?"
    print(f"\nQuestion : {query}")

    docs = retriever.invoke(query)

    print(f"\n{len(docs)} documents trouvés :\n")
    for i, doc in enumerate(docs, 1):
        print(f"{i}. Article {doc.metadata['article']} (score: {doc.metadata['score']:.4f})")
        print(f"   {doc.page_content[:100]}...")
        print()