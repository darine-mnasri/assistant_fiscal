"""Module de retrieval (recherche) pour l'assistant fiscal.

Ce module gère :
- Génération d'embeddings (BGE-M3)
- Indexation dans Qdrant
- Recherche vectorielle et hybride
- Reranking
"""

from .embedder import Embedder
from .indexer import QdrantIndexer

__all__ = ["Embedder", "QdrantIndexer"]
