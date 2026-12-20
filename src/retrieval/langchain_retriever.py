"""Retriever LangChain utilisant Qdrant.

Usage:
    from src.retrieval.langchain_retriever import create_retriever

    retriever = create_retriever()
    results = retriever.get_relevant_documents("Qu'est-ce que la résidence ?")
"""

import logging
import re
from typing import List, Optional

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue

from .embedder import Embedder

logger = logging.getLogger(__name__)

SUFFIXES = (
    "bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies|"
    "undecies|duodecies|terdecies|quaterdecies|quindecies"
)
RE_ARTICLE = re.compile(
    rf"\barticles?\s+(premier|\d+)(?:\s+({SUFFIXES})\b)?", re.IGNORECASE
)


def extraire_article(question: str) -> Optional[str]:
    """Renvoie le numéro d'article cité dans la question, ou None.

    "Que dit l'article 44 ter ?"  ->  "44 ter"
    "article premier"             ->  "1"
    "Quel est le taux de l'IS ?"  ->  None
    """
    m = RE_ARTICLE.search(question)
    if not m:
        return None
    numero = "1" if m.group(1).lower() == "premier" else m.group(1)
    if m.group(2):
        return f"{numero} {m.group(2).lower()}"
    return numero


class QdrantLangChainRetriever(BaseRetriever):
    """Retriever personnalisé utilisant Qdrant et notre Embedder."""

    embedder: Embedder
    client: QdrantClient
    collection_name: str = "corpus_fiscal"
    top_k: int = 5
    score_threshold: Optional[float] = None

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

    def _search(self, query: str) -> List[Document]:
        """Logique de recherche commune."""

        # Générer l'embedding de la question
        query_vector = self.embedder.embed_text(query)

        # Si la question cite un article, on cherche uniquement dans cet article
        article = extraire_article(query)
        filtre = None
        if article:
            filtre = Filter(
                must=[FieldCondition(key="article", match=MatchValue(value=article))]
            )

        # Récupérer plus de résultats pour compenser la déduplication
        search_limit = self.top_k * 3
        search_result = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            limit=search_limit,
            with_payload=True,
            score_threshold=self.score_threshold,
            query_filter=filtre,
        )

        # Article cité mais absent de l'index (ex. article abrogé 16 à 20) : recherche normale
        if article and not search_result:
            logger.info(f"Article {article} absent de l'index, recherche sans filtre")
            search_result = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                limit=search_limit,
                with_payload=True,
                score_threshold=self.score_threshold,
            )

        # Convertir en Documents LangChain avec déduplication par ID de passage
        documents = []
        seen_ids = set()

        for scored_point in search_result:
            payload = scored_point.payload
            passage_id = payload.get("id")

            # Dédupliquer par ID de passage
            if passage_id in seen_ids:
                continue
            seen_ids.add(passage_id)

            # Créer le document LangChain
            doc = Document(
                page_content=payload.get("texte", ""),
                metadata={
                    "id": passage_id,
                    "document_id": payload.get("document_id"),
                    "edition": payload.get("edition"),
                    "article": payload.get("article"),
                    "page_debut": payload.get("page_debut"),
                    "pages": payload.get("pages"),
                    "statut": payload.get("statut"),
                    "chemin": payload.get("chemin"),
                    "score": scored_point.score,
                    "renvois": payload.get("renvois", []),
                    "notes_bas_de_page": payload.get("notes_bas_de_page", []),
                },
            )
            documents.append(doc)

            # Arrêter si on a assez de documents uniques
            if len(documents) >= self.top_k:
                break

        logger.info(
            f"Trouvé {len(documents)} documents uniques pour la requête "
            f"(sur {len(search_result)} résultats)"
        )
        return documents


def create_retriever(
    collection_name: str = "corpus_fiscal",
    top_k: int = 5,
    score_threshold: Optional[float] = None,
    embedder: Optional[Embedder] = None,
    qdrant_client: Optional[QdrantClient] = None,
) -> QdrantLangChainRetriever:
    """Factory pour créer un retriever LangChain.

    Args:
        collection_name: Nom de la collection Qdrant
        top_k: Nombre de résultats à retourner
        score_threshold: Seuil de score minimum (optionnel)
        embedder: Instance d'Embedder (créée si None)
        qdrant_client: Client Qdrant (créé si None)

    Returns:
        Retriever LangChain prêt à l'emploi
    """

    # Créer l'embedder si nécessaire
    if embedder is None:
        logger.info("Création d'un nouvel Embedder...")
        embedder = Embedder()

    # Créer le client Qdrant si nécessaire
    if qdrant_client is None:
        logger.info("Connexion à Qdrant en mode local...")
        qdrant_client = QdrantClient(path="./qdrant_data")

    # Créer le retriever
    retriever = QdrantLangChainRetriever(
        embedder=embedder,
        client=qdrant_client,
        collection_name=collection_name,
        top_k=top_k,
        score_threshold=score_threshold,
    )

    logger.info(f"Retriever créé : collection={collection_name}, top_k={top_k}")
    return retriever


if __name__ == "__main__":
    # Test simple
    logging.basicConfig(level=logging.INFO)

    print("Test du retriever LangChain...")

    # Créer le retriever
    retriever = create_retriever(top_k=3)

    # Tester avec une question
    query = "Qu'est-ce que la résidence habituelle en Tunisie ?"
    print(f"\nQuestion : {query}")

    docs = retriever.invoke(query)

    print(f"\n{len(docs)} documents trouvés :\n")
    for i, doc in enumerate(docs, 1):
        print(f"{i}. Article {doc.metadata['article']} (score: {doc.metadata['score']:.3f})")
        print(f"   {doc.page_content[:100]}...")
        print()